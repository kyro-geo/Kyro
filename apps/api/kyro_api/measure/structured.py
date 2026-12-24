"""A small model that fills in a strict JSON schema: it reads the answers (FR-2.7) and checks their
claims (FR-2.13). PARSER_MODEL chooses the model, and with it the provider and the key (D-111).

Written from the official documentation: OpenAI's Responses API (D-030), and Anthropic's structured
outputs (`output_config.format`), read on 24 December 2026.
"""

from decimal import Decimal
from typing import Any, Protocol

import httpx2

from kyro_api.measure import claude, openai
from kyro_api.measure.provider import (
    MILLION,
    CircuitBreaker,
    JsonApi,
    ProviderError,
    Usage,
    price_in,
)
from kyro_api.settings import Settings

# An answer is cut at 40,000 characters. Urdu script can take more than one token a character.
CLAUDE_MAX_INPUT_TOKENS = 80_000
# Haiku thinks before it writes, and thinking counts as output.
CLAUDE_THINKING_TOKENS = 4_000


class StructuredModel(Protocol):
    provider: str
    model: str

    def highest_cost(self, max_output_tokens: int) -> Decimal: ...

    def fill(
        self,
        instructions: str,
        data: str,
        *,
        name: str,
        schema: dict[str, Any],
        max_output_tokens: int,
    ) -> tuple[str, Usage]:
        """One attempt: the JSON text and its usage, or ProviderError."""
        ...


class OpenAIStructured:
    provider = "openai"

    def __init__(self, client: openai.OpenAI, model: str) -> None:
        openai.price_of(model)
        self._client = client
        self.model = model

    def highest_cost(self, max_output_tokens: int) -> Decimal:
        return openai.highest_cost(self.model, searches=0, max_output_tokens=max_output_tokens)

    def fill(
        self,
        instructions: str,
        data: str,
        *,
        name: str,
        schema: dict[str, Any],
        max_output_tokens: int,
    ) -> tuple[str, Usage]:
        reply = self._client.respond(
            {
                "model": self.model,
                "instructions": instructions,
                "input": data,
                "text": {
                    "format": {
                        "type": "json_schema",
                        "name": name,
                        "strict": True,
                        "schema": schema,
                    }
                },
                "max_output_tokens": max_output_tokens,
                "reasoning": {"effort": "low"},
                "store": False,
            }
        )
        return openai.output_text(reply.raw)[0], reply.usage


class ClaudeStructured:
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
        price_in(claude.PRICES, model)
        price_in(claude.LONG_PRICES, model)
        self.model = model
        self._api = JsonApi(
            claude.URL,
            {"x-api-key": api_key, "anthropic-version": claude.API_VERSION},
            transport=transport,
            breaker=breaker,
            backup_headers={"x-api-key": backup_key} if backup_key else None,
        )

    def highest_cost(self, max_output_tokens: int) -> Decimal:
        price = price_in(claude.PRICES, self.model)
        return (
            CLAUDE_MAX_INPUT_TOKENS * price.input
            + (max_output_tokens + CLAUDE_THINKING_TOKENS) * price.output
        ) / MILLION

    def fill(
        self,
        instructions: str,
        data: str,
        *,
        name: str,
        schema: dict[str, Any],
        max_output_tokens: int,
    ) -> tuple[str, Usage]:
        raw = self._api.post(
            {
                "model": self.model,
                "max_tokens": max_output_tokens + CLAUDE_THINKING_TOKENS,
                "output_config": {
                    "effort": "low",
                    "format": {"type": "json_schema", "schema": schema},
                },
                "system": instructions,
                "messages": [{"role": "user", "content": data}],
            }
        )
        usage = claude.usage_of(self.model, raw)
        reason = raw.get("stop_reason")
        if reason == "refusal":
            raise ProviderError(f"{name}_refused", usage=usage)
        if reason == "max_tokens":
            raise ProviderError(f"{name}_cut_short", usage=usage)
        if reason != "end_turn":
            raise ProviderError(f"{name}_incomplete", usage=usage)
        return claude.output_text(raw)[0], usage


def _key(settings: Settings) -> str:
    """The key of the provider that PARSER_MODEL belongs to."""
    is_claude = settings.parser_model.startswith("claude-")
    key = settings.anthropic_api_key if is_claude else settings.openai_api_key
    return key.get_secret_value()


def can_read(settings: Settings) -> bool:
    return bool(_key(settings))


def build(settings: Settings) -> StructuredModel | None:
    """The model of PARSER_MODEL, or None without its provider's key."""
    key = _key(settings)
    if not key:
        return None
    if settings.parser_model.startswith("claude-"):
        return ClaudeStructured(
            key,
            settings.parser_model,
            backup_key=settings.anthropic_api_key_2.get_secret_value(),
        )
    return OpenAIStructured(openai.OpenAI(key), settings.parser_model)
