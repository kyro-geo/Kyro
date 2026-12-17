"""Gemini through Google's Interactions API, grounded with Google Search (FR-2.6, D-039, D-041).

Written from the official documentation read on 18 December 2026 (aistudio.google.com/docs):
the Grounding with Google Search guide, the Interactions API reference and the pricing page.
Not the Gemini app: its answers can differ.
"""

import re
from dataclasses import replace
from decimal import Decimal
from typing import Any

import httpx2

from kyro_api.measure.engines import Answer, Citation, Market, citations, without_links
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

URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
API_REVISION = "2026-05-20"  # The revision that the documentation's examples use.
MAX_OUTPUT_TOKENS = 4_000
# The API has no limit on searches. Gemini 3 and newer bill every search the model runs, so the
# highest cost assumes many; the real count replaces it after the call.
ASSUMED_MAX_SEARCHES = 10
ASSUMED_MAX_INPUT_TOKENS = 100_000

# https://aistudio.google.com/docs/pricing, read on 18 December 2026. Standard paid tier. A search
# is counted at $14 per 1,000 although the first 5,000 a month are free: the free quota is shared
# by the whole project and cannot be checked per call, so the guard never counts too little.
PRICES = {
    "gemini-3.5-flash-lite": Price(
        input=Decimal("0.30"),
        cached=Decimal("0.03"),
        cache_write=Decimal("0.30"),
        output=Decimal("2.50"),
        search=Decimal("0.014"),
    ),
}

REDIRECT_HOST = "vertexaisearch.cloud.google.com"
_DOMAIN = re.compile(r"^(?:[a-z0-9-]+\.)+[a-z]{2,}$")

COUNTRIES = {"PK": "Pakistan", "GB": "the United Kingdom", "US": "the United States"}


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
    # Tool prompts are read by the model, so they are billed as input. Thinking is billed as
    # output; it is added in case the output count leaves it out, which can only count too much.
    tokens_in = int(usage.get("total_input_tokens") or 0) + int(
        usage.get("total_tool_use_tokens") or 0
    )
    cached = min(int(usage.get("total_cached_tokens") or 0), tokens_in)
    tokens_out = int(usage.get("total_output_tokens") or 0) + int(
        usage.get("total_thought_tokens") or 0
    )
    counted = sum(
        int(item.get("count") or 0)
        for item in usage.get("grounding_tool_count") or []
        if isinstance(item, dict) and item.get("type") == "google_search"
    )
    # "Search queries returned in the API response are not a billing count", but each one the
    # model ran is billed: the larger of the two is used.
    queries = sum(len(_queries(step)) or 1 for step in _steps(raw, "google_search_call"))
    searches = max(counted, queries)
    cost = (
        searches * price.search
        + ((tokens_in - cached) * price.input + cached * price.cached + tokens_out * price.output)
        / MILLION
    )
    model_id = str(raw.get("model") or model)
    return Usage(model_id, tokens_in, cached, tokens_out, searches, cost, known=bool(usage))


def _steps(raw: dict[str, Any], kind: str) -> list[dict[str, Any]]:
    return [
        step
        for step in raw.get("steps") or []
        if isinstance(step, dict) and step.get("type") == kind
    ]


def _queries(step: dict[str, Any]) -> list[str]:
    arguments = step.get("arguments") or {}
    # The reference names "queries"; its example uses "query".
    found = arguments.get("queries") or arguments.get("query") or []
    return [found] if isinstance(found, str) else [str(query) for query in found]


def output_text(raw: dict[str, Any]) -> tuple[str, list[dict[str, Any]]]:
    """The text of the answer and its notes. Gemini counts positions in UTF-8 bytes."""
    parts = [
        (str(content.get("text") or ""), list(content.get("annotations") or []))
        for step in _steps(raw, "model_output")
        for content in step.get("content") or []
        if isinstance(content, dict) and content.get("type") == "text"
    ]
    return text_and_notes(parts, byte_offsets=True)


def search_suggestions(raw: dict[str, Any]) -> str | None:
    """Google's snippet, which its terms require to be shown with the answer (D-041)."""
    for step in _steps(raw, "google_search_result"):
        snippet = step.get("search_suggestions")
        if isinstance(snippet, str) and snippet.strip():
            return snippet
    return None


def real_domains(found: list[Citation]) -> list[Citation]:
    """FR-2.6: Google may link through its own redirect. Its title is then the source's domain.
    The redirect is never opened: the terms bar collecting the links (D-041)."""
    resolved = []
    for citation in found:
        title = citation.title.strip().lower().removeprefix("www.")
        if citation.domain.endswith(REDIRECT_HOST) and _DOMAIN.match(title):
            citation = replace(citation, domain=title)
        resolved.append(citation)
    return resolved


def place_of(market: Market) -> str | None:
    """The API has no location field, so the place is said in words (D-041)."""
    country = COUNTRIES.get(market.country or "", market.country)
    place = ", ".join(part for part in (market.city, country) if part)
    if not place:
        return None
    return f"The person asking is in {place}. Answer for someone there."


class Gemini:
    id = "gemini"
    provider = "google"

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
            URL,
            {"x-goog-api-key": api_key, "Api-Revision": API_REVISION},
            transport=transport,
            breaker=breaker,
            rate_limited=lambda _body: True,  # Google answers RESOURCE_EXHAUSTED for both.
        )

    @property
    def highest_cost(self) -> Decimal:
        return highest_cost(self.model)

    def ask(self, question: str, market: Market) -> Answer:
        payload: dict[str, Any] = {
            "model": self.model,
            "input": question,
            "tools": [{"type": "google_search"}],
            "generation_config": {"max_output_tokens": MAX_OUTPUT_TOKENS, "thinking_level": "low"},
            "store": False,
        }
        place = place_of(market)
        if place:
            payload["system_instruction"] = place
        raw = self._api.post(payload)
        usage = usage_of(self.model, raw)
        status = raw.get("status")
        if status != "completed":
            # Half an answer would look like one that does not name the business.
            code = "answer_incomplete" if status == "incomplete" else "answer_failed"
            raise ProviderError(code, retry=status == "failed", usage=usage)
        text, notes = output_text(raw)
        if not text.strip():
            raise ProviderError("answer_empty", usage=usage)
        if not _steps(raw, "google_search_call"):
            # Without a search the answer comes from memory and has no sources.
            raise ProviderError("answer_without_search", retry=True, usage=usage)
        links = [note for note in notes if note.get("type") == "url_citation"]
        return Answer(
            text=text.replace("\x00", ""),
            names_text=without_links(text, links),
            citations=real_domains(citations(links)),
            raw=raw,
            usage=usage,
            search_suggestions=search_suggestions(raw),
        )
