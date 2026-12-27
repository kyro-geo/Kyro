"""The writing model: Claude Sonnet 5.5 through Anthropic's Messages API (FR-4.2, D-061).

Written from Anthropic's documentation as summarised in the Claude API reference on 18 December
2026: model `claude-sonnet-5-5`, $2 per million input tokens, $10 per million output tokens,
$0.10 per million cached input tokens; structured outputs through `output_config.format`;
adaptive thinking is always on and billed as output. Raw HTTP like the engine adapters (D-043), so
the spend guard reserves money before each single attempt.

The model only proposes. Every edit goes through the fact guard before anyone sees it, and the
model's text is data: it is never run, rendered as HTML, or published.
"""

import json
from decimal import Decimal
from importlib.resources import files
from typing import Any

import httpx2
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from kyro_api.improve.pack import ContextPack
from kyro_api.measure import claude
from kyro_api.measure.accuracy import _schema
from kyro_api.measure.claude import API_VERSION, URL
from kyro_api.measure.provider import (
    MILLION,
    CircuitBreaker,
    JsonApi,
    Price,
    ProviderError,
    Usage,
    price_in,
)

REWRITE_VERSION = "rewrite_section.v2"  # v2: FAQ pairs too (FR-4.3, D-067).
REWRITE = files(__package__).joinpath("prompts", f"{REWRITE_VERSION}.txt").read_text("utf-8")
MAX_OUTPUT_TOKENS = 8_000  # Thinking counts as output.
ASSUMED_MAX_INPUT_TOKENS = 20_000  # A context pack is at most about 60,000 characters.
MAX_EDITS = 5
MAX_FAQS = 3
# https://platform.claude.com/docs/en/about-claude/pricing, as of 18 December 2026. No cache is
# written, so cache writes are never billed.
PRICES = {
    "claude-sonnet-5-5": Price(
        input=Decimal("2.00"),
        cached=Decimal("0.10"),
        cache_write=Decimal("2.50"),
        output=Decimal("10.00"),
        search=Decimal(0),
    ),
    # Its price for prompts up to 100,000 tokens; every prompt sent through here is shorter.
    "claude-haiku-5-5": claude.PRICES["claude-haiku-5-5"],
}


class ProposedEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    original: str = Field(max_length=4_000)
    proposed: str = Field(max_length=4_000)
    evidence: list[str] = Field(max_length=20)
    why: str = Field(max_length=300)


class ProposedFaq(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_number: int  # 1-based, into the context pack's questions.
    question: str = Field(max_length=300)
    answer: str = Field(max_length=1_500)
    evidence: list[str] = Field(max_length=20)
    why: str = Field(max_length=300)


class Proposal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    edits: list[ProposedEdit] = Field(max_length=MAX_EDITS)
    faqs: list[ProposedFaq] = Field(default_factory=list, max_length=MAX_FAQS)


def schema(model: type[BaseModel] = Proposal) -> dict[str, Any]:
    """The strict schema without size limits, which structured outputs do not take; the limits
    are checked again when the reply is read."""
    found = _schema(model)

    def plain(node: Any) -> None:
        if isinstance(node, dict):
            node.pop("maxItems", None)
            for value in node.values():
                plain(value)
        elif isinstance(node, list):
            for value in node:
                plain(value)

    plain(found)
    return found


def highest_cost(model: str) -> Decimal:
    price = price_in(PRICES, model)
    return (ASSUMED_MAX_INPUT_TOKENS * price.input + MAX_OUTPUT_TOKENS * price.output) / MILLION


def usage_of(model: str, raw: dict[str, Any]) -> Usage:
    usage = raw.get("usage") or {}
    plain = int(usage.get("input_tokens") or 0)
    cached = int(usage.get("cache_read_input_tokens") or 0)
    written = int(usage.get("cache_creation_input_tokens") or 0)
    tokens_out = int(usage.get("output_tokens") or 0)
    price = price_in(PRICES, model)
    cost = (
        plain * price.input
        + cached * price.cached
        + written * price.cache_write
        + tokens_out * price.output
    ) / MILLION
    return Usage(
        str(raw.get("model") or model),
        plain + cached + written,
        cached,
        tokens_out,
        0,
        cost,
        known=bool(usage),
    )


def _text(raw: dict[str, Any]) -> str:
    return "".join(
        str(block.get("text") or "")
        for block in raw.get("content") or []
        if isinstance(block, dict) and block.get("type") == "text"
    )


class Writer:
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
        self.model = model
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

    def structured(
        self,
        system: str,
        content: str,
        schema: dict[str, Any],
        *,
        max_tokens: int,
        timeout: float | None = None,
    ) -> tuple[Any, Usage]:
        """One call with a strict JSON schema. Returns the parsed JSON and the usage; a refusal,
        a cut-off or invalid JSON is a ProviderError that still carries the usage, so the spend
        guard records what was paid."""
        raw = self._api.post(
            {
                "model": self.model,
                "max_tokens": max_tokens,
                "output_config": {
                    "effort": "medium",
                    "format": {"type": "json_schema", "schema": schema},
                },
                "system": system,
                "messages": [{"role": "user", "content": content}],
            },
            timeout=timeout,
        )
        usage = usage_of(self.model, raw)
        reason = raw.get("stop_reason")
        if reason == "refusal":
            raise ProviderError("rewrite_refused", usage=usage)
        if reason == "max_tokens":
            raise ProviderError("rewrite_cut_short", usage=usage)
        if reason != "end_turn":
            raise ProviderError("rewrite_incomplete", usage=usage)
        try:
            return json.loads(_text(raw)), usage
        except ValueError:
            raise ProviderError("rewrite_invalid", usage=usage) from None

    def rewrite(self, pack: ContextPack) -> tuple[Proposal, Usage]:
        found, usage = self.structured(
            REWRITE, pack.render(), schema(), max_tokens=MAX_OUTPUT_TOKENS
        )
        try:
            return Proposal.model_validate(found), usage
        except ValidationError:
            raise ProviderError("rewrite_invalid", usage=usage) from None
