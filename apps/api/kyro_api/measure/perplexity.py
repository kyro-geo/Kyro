"""Perplexity through its Agent API with the `web_search` tool (FR-2.6, D-042).

Written from the official documentation read on 18 December 2026 (docs.perplexity.ai): the Agent
API, its web search tool, the guide for moving from Sonar, and the pricing page. Sonar's chat
completions are legacy. Not the Perplexity app: its answers can differ.
"""

import re
from decimal import Decimal, InvalidOperation
from typing import Any
from urllib.parse import urlsplit

import httpx2

from kyro_api.measure.engines import Answer, Citation, Market, clean_source
from kyro_api.measure.provider import (
    MILLION,
    CircuitBreaker,
    JsonApi,
    Price,
    ProviderError,
    Usage,
    price_in,
    text_and_notes,
)

URL = "https://api.perplexity.ai/v1/agent"
MAX_OUTPUT_TOKENS = 4_000
# The tool has no documented limit on searches; the highest cost assumes several.
ASSUMED_MAX_SEARCHES = 5
ASSUMED_MAX_INPUT_TOKENS = 60_000

# https://docs.perplexity.ai/getting-started/pricing, read on 18 December 2026. A search with the
# standard search type costs $2.50 per 1,000.
PRICES = {
    "perplexity/sonar": Price(
        input=Decimal("0.25"),
        cached=Decimal("0.0625"),
        cache_write=Decimal("0.25"),
        output=Decimal("2.50"),
        search=Decimal("0.0025"),
    ),
}

_MARK = re.compile(r"\[(\d{1,3})\]")


def highest_cost(model: str) -> Decimal:
    price = price_in(PRICES, model)
    return (
        ASSUMED_MAX_SEARCHES * price.search
        + ASSUMED_MAX_INPUT_TOKENS * price.input / MILLION
        + MAX_OUTPUT_TOKENS * price.output / MILLION
    )


def usage_of(model: str, raw: dict[str, Any]) -> Usage:
    price = price_in(PRICES, model)
    usage = raw.get("usage") or {}
    tokens_in = int(usage.get("input_tokens") or 0)
    cached = min(
        int((usage.get("input_tokens_details") or {}).get("cached_tokens") or 0), tokens_in
    )
    tokens_out = int(usage.get("output_tokens") or 0)
    search = ((usage.get("tool_calls_details") or {}).get("search_web")) or {}
    steps = sum(1 for item in raw.get("output") or [] if item.get("type") == "search_results")
    searches = max(int(search.get("invocation") or 0), steps)
    computed = (
        searches * price.search
        + ((tokens_in - cached) * price.input + cached * price.cached + tokens_out * price.output)
        / MILLION
    )
    # Perplexity states its own price for the call; it wins when it is given in US dollars.
    cost = computed
    stated = usage.get("cost") or {}
    if stated.get("currency", "USD") == "USD" and stated.get("total_cost") is not None:
        try:
            cost = Decimal(str(stated["total_cost"]))
        except InvalidOperation:
            cost = computed
    model_id = str(raw.get("model") or model)
    return Usage(model_id, tokens_in, cached, tokens_out, searches, cost, known=bool(usage))


def sources(raw: dict[str, Any]) -> dict[int, dict[str, Any]]:
    """Every search result, by the number the answer uses for it."""
    found: dict[int, dict[str, Any]] = {}
    for item in raw.get("output") or []:
        if item.get("type") != "search_results":
            continue
        for result in item.get("results") or []:
            number = result.get("id")
            if isinstance(number, int) and not isinstance(number, bool):
                found.setdefault(number, result)
    return found


def output_text(raw: dict[str, Any]) -> str:
    parts: list[tuple[str, list[dict[str, Any]]]] = [
        (str(part.get("text") or ""), [])
        for item in raw.get("output") or []
        if item.get("type") == "message"
        for part in item.get("content") or []
        if part.get("type") == "output_text"
    ]
    text, _ = text_and_notes(parts)
    return text


def cited(text: str, results: dict[int, dict[str, Any]]) -> list[Citation]:
    """The results the answer points to with [n], in order. When it points to none, every result:
    they are the sources Perplexity used (the markers depend on the prompt)."""
    numbers = [int(mark) for mark in _MARK.findall(text) if int(mark) in results]
    chosen = numbers or sorted(results)
    found: dict[str, Citation] = {}
    for number in chosen:
        result = results[number]
        url = clean_source(str(result.get("url") or ""))
        if url and url not in found:
            domain = (urlsplit(url).hostname or "").removeprefix("www.")
            found[url] = Citation(url, " ".join(str(result.get("title") or "").split()), domain)
    return list(found.values())


class Perplexity:
    id = "perplexity"
    provider = "perplexity"

    def __init__(
        self,
        api_key: str,
        model: str,
        *,
        transport: httpx2.BaseTransport | None = None,
        breaker: CircuitBreaker | None = None,
    ) -> None:
        price_in(PRICES, model)
        self.model = model
        self._api = JsonApi(
            URL, {"Authorization": f"Bearer {api_key}"}, transport=transport, breaker=breaker
        )

    @property
    def highest_cost(self) -> Decimal:
        return highest_cost(self.model)

    def ask(self, question: str, market: Market) -> Answer:
        search: dict[str, Any] = {"type": "web_search", "search_type": "web"}
        place = {key: value for key, value in (("country", market.country), ("city", market.city))
                 if value}  # fmt: skip
        if place:
            search["user_location"] = place
        raw = self._api.post(
            {
                "model": self.model,
                "input": question,
                "tools": [search],
                "max_output_tokens": MAX_OUTPUT_TOKENS,
            }
        )
        usage = usage_of(self.model, raw)
        status = raw.get("status", "completed")
        if status != "completed":
            # Half an answer would look like one that does not name the business.
            raise ProviderError("answer_incomplete", retry=status == "failed", usage=usage)
        text = output_text(raw)
        if not text.strip():
            raise ProviderError("answer_empty", usage=usage)
        results = sources(raw)
        if not results:
            # Without a search the answer comes from memory and has no sources.
            raise ProviderError("answer_without_search", retry=True, usage=usage)
        return Answer(
            text=text.replace("\x00", ""),
            # A source number is not a business name.
            names_text=_MARK.sub(" ", text),
            citations=cited(text, results),
            raw=raw,
            usage=usage,
        )
