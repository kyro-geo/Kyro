"""Claude through Anthropic's Messages API with the web search tool (FR-2.6, D-043).

Written from the official documentation read on 18 December 2026 (platform.claude.com/docs): the
web search tool, the models overview and the pricing page. Raw HTTP like the other adapters, so
that the spend guard reserves money before each single attempt; an SDK's own retries would pass
around it. Not the Claude app: its answers can differ.
"""

from decimal import Decimal
from typing import Any

import httpx2

from kyro_api.measure.engines import Answer, Market, citations
from kyro_api.measure.provider import (
    MILLION,
    CircuitBreaker,
    JsonApi,
    Price,
    ProviderError,
    Usage,
    price_in,
)

URL = "https://api.anthropic.com/v1/messages"
API_VERSION = "2023-06-01"
# The basic web search tool: no code execution, a fixed number of searches, every model.
SEARCH_TOOL = "web_search_20250305"
MAX_SEARCHES = 3
MAX_OUTPUT_TOKENS = 4_000
LONG_PROMPT = 100_000  # Above this many input tokens, Haiku 5.5's higher prices apply.
ASSUMED_MAX_INPUT_TOKENS = 150_000  # Search results count as input; there is no fixed limit.

# https://platform.claude.com/docs/en/about-claude/pricing, read on 18 December 2026. A search
# costs $10 per 1,000; a failed search is not billed. Cache writes are not used.
PRICES = {
    "claude-haiku-5-5": Price(
        input=Decimal("0.10"),
        cached=Decimal("0.01"),
        cache_write=Decimal("0.125"),
        output=Decimal("0.50"),
        search=Decimal("0.01"),
    ),
}
LONG_PRICES = {
    "claude-haiku-5-5": Price(
        input=Decimal("0.50"),
        cached=Decimal("0.05"),
        cache_write=Decimal("0.625"),
        output=Decimal("2.50"),
        search=Decimal("0.01"),
    ),
}


def highest_cost(model: str) -> Decimal:
    price = price_in(LONG_PRICES, model)
    return (
        MAX_SEARCHES * price.search
        + ASSUMED_MAX_INPUT_TOKENS * max(price.input, price.cache_write) / MILLION
        + MAX_OUTPUT_TOKENS * price.output / MILLION
    )


def usage_of(model: str, raw: dict[str, Any]) -> Usage:
    usage = raw.get("usage") or {}
    plain = int(usage.get("input_tokens") or 0)
    cached = int(usage.get("cache_read_input_tokens") or 0)
    written = int(usage.get("cache_creation_input_tokens") or 0)
    tokens_in = plain + cached + written
    tokens_out = int(usage.get("output_tokens") or 0)  # Thinking is billed as output.
    searches = int((usage.get("server_tool_use") or {}).get("web_search_requests") or 0)
    # The whole prompt decides the price tier.
    price = price_in(LONG_PRICES if tokens_in > LONG_PROMPT else PRICES, model)
    cost = (
        searches * price.search
        + (
            plain * price.input
            + cached * price.cached
            + written * price.cache_write
            + tokens_out * price.output
        )
        / MILLION
    )
    model_id = str(raw.get("model") or model)
    return Usage(model_id, tokens_in, cached, tokens_out, searches, cost, known=bool(usage))


def output_text(raw: dict[str, Any]) -> tuple[str, list[dict[str, Any]]]:
    """The answer's text blocks, joined as written: Claude splits sentences at each citation.
    Each citation becomes a note in the shape the other engines use."""
    text, notes = "", []
    for block in raw.get("content") or []:
        if not isinstance(block, dict) or block.get("type") != "text":
            continue
        part = str(block.get("text") or "")
        for citation in block.get("citations") or []:
            if isinstance(citation, dict) and citation.get("type") == "web_search_result_location":
                notes.append(
                    {
                        "type": "url_citation",
                        "url": citation.get("url"),
                        "title": citation.get("title"),
                        "start_index": len(text),
                        "end_index": len(text) + len(part),
                    }
                )
        text += part
    return text.strip(), notes


def searched(raw: dict[str, Any]) -> bool:
    """True when at least one search returned results. Errors come back inside a 200 reply."""
    return any(
        isinstance(block, dict)
        and block.get("type") == "web_search_tool_result"
        and isinstance(block.get("content"), list)
        for block in raw.get("content") or []
    )


class Claude:
    id = "claude"
    provider = "anthropic"

    def __init__(
        self,
        api_key: str,
        model: str,
        *,
        backup_key: str = "",
        transport: httpx2.BaseTransport | None = None,
        breaker: CircuitBreaker | None = None,
    ) -> None:
        price_in(PRICES, model)
        price_in(LONG_PRICES, model)
        self.model = model
        self._refused_countries: set[str] = set()
        self._api = JsonApi(
            URL,
            {"x-api-key": api_key, "anthropic-version": API_VERSION},
            transport=transport,
            breaker=breaker,
            backup_headers={"x-api-key": backup_key} if backup_key else None,
        )

    @property
    def highest_cost(self) -> Decimal:
        return highest_cost(self.model)

    def _search(self, question: str, place: dict[str, str]) -> dict[str, Any]:
        search: dict[str, Any] = {
            "type": SEARCH_TOOL,
            "name": "web_search",
            "max_uses": MAX_SEARCHES,
        }
        if place:
            search["user_location"] = {"type": "approximate", **place}
        return self._api.post(
            {
                "model": self.model,
                "max_tokens": MAX_OUTPUT_TOKENS,
                "output_config": {"effort": "low"},
                "tools": [search],
                "messages": [{"role": "user", "content": question}],
            }
        )

    def ask(self, question: str, market: Market) -> Answer:
        place = {}
        if market.country and market.country not in self._refused_countries:
            place["country"] = market.country
        if market.city:
            place["city"] = market.city
        try:
            raw = self._search(question, place)
        except ProviderError as error:
            # The search tool takes only some countries ("Country code PK is not supported", 28
            # December 2026) and no list is published. A refused request is not billed, so the
            # question is asked again with the city only. A country is remembered when that works.
            if error.code != "provider_refused_request" or "country" not in place:
                raise
            country = place.pop("country")
            raw = self._search(question, place)
            self._refused_countries.add(country)
        usage = usage_of(self.model, raw)
        reason = raw.get("stop_reason")
        if reason == "refusal":
            raise ProviderError("answer_refused", usage=usage)
        if reason == "max_tokens":
            # Half an answer would look like one that does not name the business.
            raise ProviderError("answer_cut_short", usage=usage)
        if reason != "end_turn":
            raise ProviderError("answer_incomplete", retry=reason == "pause_turn", usage=usage)
        text, notes = output_text(raw)
        if not text:
            raise ProviderError("answer_empty", usage=usage)
        if not searched(raw):
            # Without a search the answer comes from memory and has no sources.
            raise ProviderError("answer_without_search", retry=True, usage=usage)
        return Answer(
            text=text.replace("\x00", ""),
            names_text=text.replace("\x00", ""),
            citations=citations(notes),
            raw=raw,
            usage=usage,
        )
