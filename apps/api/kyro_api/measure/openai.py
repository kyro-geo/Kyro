"""OpenAI's Responses API over HTTP: one call, its errors and its cost.

Written from the official documentation read on 17 December 2026 (D-030).
"""

from dataclasses import dataclass
from decimal import Decimal
from typing import Any

import httpx2

# Shared names, also imported from here by older modules.
from kyro_api.measure.provider import ATTEMPTS as ATTEMPTS
from kyro_api.measure.provider import MILLION, JsonApi, Price, price_in, text_and_notes
from kyro_api.measure.provider import CircuitBreaker as CircuitBreaker
from kyro_api.measure.provider import ProviderError as ProviderError
from kyro_api.measure.provider import Usage as Usage
from kyro_api.measure.provider import backoff as backoff
from kyro_api.measure.provider import storable as storable

URL = "https://api.openai.com/v1/responses"
MAX_CONTEXT_TOKENS = 128_000  # The limit of the web search tool for one step.


# https://developers.openai.com/api/docs/pricing, read on 17 December 2026. A model that is not
# listed cannot be used, because its cost could not be limited.
PRICES = {
    "gpt-6-luna": Price(Decimal("0.10"), Decimal("0.01"), Decimal("0.125"), Decimal("0.50")),
}


@dataclass(frozen=True)
class Reply:
    raw: dict[str, Any]
    usage: Usage


def price_of(model: str) -> Price:
    return price_in(PRICES, model)


def highest_cost(model: str, *, searches: int, max_output_tokens: int) -> Decimal:
    price = price_of(model)
    # After each search the model reads everything again.
    tokens_in = (searches + 1) * MAX_CONTEXT_TOKENS if searches else 20_000
    return (
        searches * price.search
        + tokens_in * max(price.input, price.cache_write) / MILLION
        + max_output_tokens * price.output / MILLION
    )


def usage_of(model: str, raw: dict[str, Any]) -> Usage:
    price = price_of(model)
    usage = raw.get("usage") or {}
    details = usage.get("input_tokens_details") or {}
    tokens_in = int(usage.get("input_tokens") or 0)
    cached = min(int(details.get("cached_tokens") or 0), tokens_in)
    written = min(int(details.get("cache_write_tokens") or 0), tokens_in - cached)
    tokens_out = int(usage.get("output_tokens") or 0)
    # "Search actions incur a tool call cost." Opening a page is not described as one.
    searches = sum(
        item.get("type") == "web_search_call"
        and (item.get("action") or {}).get("type", "search") == "search"
        for item in raw.get("output") or []
    )
    cost = (
        searches * price.search
        + (
            (tokens_in - cached - written) * price.input
            + cached * price.cached
            + written * price.cache_write
            + tokens_out * price.output
        )
        / MILLION
    )
    model_id = str(raw.get("model") or model)
    return Usage(model_id, tokens_in, cached, tokens_out, searches, cost, known=bool(usage))


class OpenAI:
    def __init__(
        self,
        api_key: str,
        *,
        transport: httpx2.BaseTransport | None = None,
        breaker: CircuitBreaker | None = None,
    ) -> None:
        self._api = JsonApi(
            URL, {"Authorization": f"Bearer {api_key}"}, transport=transport, breaker=breaker
        )

    def respond(self, payload: dict[str, Any]) -> Reply:
        """One attempt. The caller reserves the money before each one."""
        raw = self._api.post(payload)
        usage = usage_of(payload["model"], raw)
        status = raw.get("status")
        if status != "completed":
            reason = (raw.get("incomplete_details") or {}).get("reason")
            # Half an answer would look like one that does not name the business.
            code = "answer_cut_short" if reason == "max_output_tokens" else "answer_incomplete"
            raise ProviderError(code, retry=status == "failed", usage=usage)
        return Reply(raw, usage)


def output_text(raw: dict[str, Any]) -> tuple[str, list[dict[str, Any]]]:
    """The text of the answer, with its notes placed against that text."""
    parts = [
        (part.get("text") or "", list(part.get("annotations") or []))
        for item in raw.get("output") or []
        if item.get("type") == "message"
        for part in item.get("content") or []
        if part.get("type") == "output_text"
    ]
    return text_and_notes(parts)
