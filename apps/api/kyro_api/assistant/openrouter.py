"""The assistant's model through OpenRouter's Chat Completions API (D-143).

Written from the documentation read on 28 December 2026 (openrouter.ai/docs): structured outputs,
provider selection, usage and errors. Raw HTTP like the other adapters (D-043), so the spend guard
reserves money before each single attempt.
"""

import json
from decimal import Decimal, InvalidOperation
from typing import Any

import httpx2

from kyro_api.measure.provider import (
    MILLION,
    CircuitBreaker,
    JsonApi,
    Price,
    ProviderError,
    Usage,
    price_in,
)

URL = "https://openrouter.ai/api/v1/chat/completions"
# openrouter.ai/api/v1/models, read on 28 December 2026, for prompts under 100,000 tokens; the
# assistant's are far shorter. A model that is not listed cannot be used, because its cost could
# not be limited.
PRICES = {
    "anthropic/claude-haiku-5.5": Price(
        input=Decimal("0.10"),
        cached=Decimal("0.01"),
        cache_write=Decimal("0.125"),
        output=Decimal("0.50"),
        search=Decimal(0),
    ),
}


def usage_of(model: str, raw: dict[str, Any]) -> Usage:
    usage = raw.get("usage") or {}
    tokens_in = int(usage.get("prompt_tokens") or 0)
    details = usage.get("prompt_tokens_details") or {}
    cached = min(int(details.get("cached_tokens") or 0), tokens_in)
    tokens_out = int(usage.get("completion_tokens") or 0)  # Reasoning is counted here too.
    price = price_in(PRICES, model)
    cost = (
        (tokens_in - cached) * price.input + cached * price.cached + tokens_out * price.output
    ) / MILLION
    try:  # What OpenRouter charged, in credits (US dollars). With an own provider key it is 0.
        cost = max(cost, Decimal(str(usage.get("cost") or 0)))
    except InvalidOperation:
        pass
    model_id = str(raw.get("model") or model)
    return Usage(model_id, tokens_in, cached, tokens_out, 0, cost, known=bool(usage))


class OpenRouter:
    provider = "openrouter"

    def __init__(
        self,
        api_key: str,
        model: str,
        *,
        transport: httpx2.BaseTransport | None = None,
        breaker: CircuitBreaker | None = None,
    ) -> None:
        self.price = price_in(PRICES, model)
        self.model = model
        self._api = JsonApi(
            URL,
            {"Authorization": f"Bearer {api_key}"},
            transport=transport,
            breaker=breaker,
            rate_limited=lambda _: True,  # Used-up credits come as 402, not as 429.
        )

    def structured(
        self,
        system: str,
        content: str,
        schema: dict[str, Any],
        *,
        max_tokens: int,
        timeout: float | None = None,
    ) -> tuple[Any, Usage]:
        """One call with a strict JSON schema. Returns the parsed JSON and the usage; every failure
        is a ProviderError that carries the usage when there is one."""
        raw = self._api.post(
            {
                "model": self.model,
                "max_tokens": max_tokens,
                "reasoning": {"effort": "low"},
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": content},
                ],
                "response_format": {
                    "type": "json_schema",
                    "json_schema": {"name": "reply", "strict": True, "schema": schema},
                },
                "provider": {
                    "require_parameters": True,  # Else the schema may be ignored.
                    "data_collection": "deny",  # The data is the owner's: no provider may keep it.
                    # Never dearer than the price the spend guard reserved.
                    "max_price": {
                        "prompt": float(self.price.input),
                        "completion": float(self.price.output),
                    },
                },
            },
            timeout=timeout,
        )
        usage = usage_of(self.model, raw)
        choices = raw.get("choices")
        choice = choices[0] if isinstance(choices, list) and choices else None
        # An error can come inside a 200 reply, at the top or on the choice.
        if raw.get("error") or not isinstance(choice, dict) or choice.get("error"):
            raise ProviderError("provider_error", retry=True, usage=usage if usage.known else None,
                                maybe_billed=True)  # fmt: skip
        message = choice.get("message")
        if not isinstance(message, dict):
            message = {}
        reason = choice.get("finish_reason")
        if reason == "content_filter" or message.get("refusal"):
            raise ProviderError("rewrite_refused", usage=usage)
        if reason == "length":
            raise ProviderError("rewrite_cut_short", usage=usage)
        if reason != "stop":
            raise ProviderError("rewrite_incomplete", usage=usage)
        try:
            return json.loads(message.get("content") or ""), usage
        except (TypeError, ValueError):
            raise ProviderError("rewrite_invalid", usage=usage) from None
