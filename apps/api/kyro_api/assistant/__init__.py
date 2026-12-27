"""The in-app assistant (FR-8.5, FR-8.6, FR-8.7, BR-30, BR-33, D-010, D-120, API-17).

It answers from the owner's measured data and nothing else. A question it cannot answer, an answer
that does not stand up to the data, or a wish to talk to a person becomes a support ticket: it
never guesses. It is behind the feature flag `assistant`, off until the team turns it on, and every
message counts against the plan's daily limit and the spend caps.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, time, timedelta
from decimal import Decimal
from functools import lru_cache
from importlib.resources import files
from threading import Lock
from typing import Annotated, Any, Literal
from uuid import UUID, uuid4

import psycopg
import structlog
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from kyro_api import support
from kyro_api.assistant import context as contexts
from kyro_api.assistant import rules
from kyro_api.assistant.openrouter import PRICES, OpenRouter
from kyro_api.auth import CurrentUser
from kyro_api.brands import Brand, limits, own_brand
from kyro_api.db import Database
from kyro_api.entitlements import Entitlements
from kyro_api.errors import problem, responses
from kyro_api.improve.writer import schema
from kyro_api.measure.provider import MILLION, ProviderError, Usage
from kyro_api.measure.spend import Payer, SpendCapReachedError, SpendGuard
from kyro_api.settings import Settings, get_settings
from kyro_api.text import is_plain

log = structlog.stdlib.get_logger(__name__)
router = APIRouter(prefix="/api/assistant", tags=["assistant"])
Connection = psycopg.Connection[Any]

FLAG = "assistant"
METRIC = "assistant_messages_day"
PURPOSE = "assistant"
PROMPT_VERSION = "assistant.v1"
PROMPT = files(__package__).joinpath("prompts", f"{PROMPT_VERSION}.txt").read_text("utf-8")
MAX_OUTPUT_TOKENS = 2_000  # Thinking counts as output; the answer is a few sentences.
MAX_QUESTION = 1_000
MAX_EARLIER = 3
# The upper bound the spend guard holds, at a conservative 1.5 characters a token. Escaping can
# make a character longer, so the texts count double.
MAX_INPUT_TOKENS = int(
    (2 * (contexts.MOST_CHARS + (1 + MAX_EARLIER) * MAX_QUESTION) + len(PROMPT)) / 1.5
)
TIMEOUT = 8.0  # FR-8.5: an answer within 10 s, with the time to read the data.
MOST_FAILURES = 10  # A failed message is given back, but not without end.
# Each message holds one of the API's 10 database connections while the model writes.
MOST_AT_ONCE = 4
_working: set[UUID] = set()
_lock = Lock()

Screen = Literal[
    "dashboard", "scan", "queries", "competitors", "improve", "results", "blog", "pages",
    "offsite", "settings", "help",
]  # fmt: skip
LINKS: dict[str, tuple[str, str]] = {
    "dashboard": ("Dashboard", "/dashboard"),
    "website_scan": ("Website Scan", "/scan"),
    "ai_queries": ("AI Queries", "/queries"),
    "competitors": ("Competitors", "/competitors"),
    "improve_pages": ("Improve Pages", "/improve"),
    "results": ("Results", "/results"),
    "blog_writer": ("Blog Writer", "/blog-writer"),
    "page_builder": ("Page Builder", "/page-builder"),
    "off_site": ("Off-Site", "/offsite"),
    "plan_and_billing": ("Plan & billing", "/settings?tab=billing"),
    "usage": ("Usage", "/settings?tab=usage"),
}


class Proposal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    outcome: Literal["answered", "cannot_answer", "wants_person"]
    answer: str = Field(max_length=1_500)
    screen: Literal[
        "dashboard", "website_scan", "ai_queries", "competitors", "improve_pages", "results",
        "blog_writer", "page_builder", "off_site", "plan_and_billing", "usage", "none",
    ]  # fmt: skip


class Link(BaseModel):
    title: str
    href: str


class AssistantState(BaseModel):
    enabled: bool
    left: int | None  # Messages left today; None: no limit.
    resets_at: datetime


class AssistantReply(BaseModel):
    answer: str
    link: Link | None
    ticket_id: UUID | None  # The question went to the team (BR-33).
    left: int | None


class Message(support.Lines):
    brand_id: UUID
    module: Screen
    message: str = Field(min_length=2, max_length=MAX_QUESTION)
    earlier: list[Annotated[str, Field(max_length=MAX_QUESTION)]] = Field(
        default=[], max_length=MAX_EARLIER
    )

    @field_validator("earlier")
    @classmethod
    def storable_lines(cls, value: list[str]) -> list[str]:
        if not all(is_plain(text, lines=True) for text in value):
            raise ValueError("Use plain text.")
        return value


@lru_cache(maxsize=2)
def _writer(key: str, model: str) -> OpenRouter:
    """One client for the process, so that its circuit breaker sees every call."""
    return OpenRouter(key, model)


def get_writer(settings: Annotated[Settings, Depends(get_settings)]) -> OpenRouter | None:
    key = settings.openrouter_api_key.get_secret_value()
    if not key:
        return None
    if settings.assistant_model not in PRICES:  # Its cost could not be limited: off, not a 500.
        log.error("assistant_model_without_price", model=settings.assistant_model)
        return None
    return _writer(key, settings.assistant_model)


def get_spend_guard(
    connection: Database, settings: Annotated[Settings, Depends(get_settings)]
) -> SpendGuard:
    return SpendGuard(connection, settings.spend_cap_total_usd, settings.spend_cap_user_usd)


def highest_cost(writer: OpenRouter) -> Decimal:
    price = writer.price
    return (MAX_INPUT_TOKENS * price.input + MAX_OUTPUT_TOKENS * price.output) / MILLION


def _on(connection: Connection) -> bool:
    row = connection.execute("select enabled from feature_flags where key = %s", (FLAG,)).fetchone()
    return bool(row and row[0])


def _resets_at(rights: Entitlements) -> datetime:
    return datetime.combine(rights.period_start(METRIC), time(), UTC) + timedelta(days=1)


def _left(connection: Connection, rights: Entitlements) -> int | None:
    limit = rights.limit(METRIC)
    if limit is None:
        return None
    row = connection.execute(
        "select coalesce(sum(amount), 0)::int from usage_events where user_id = %s "
        "and metric = %s and period_start = %s and released_at is null",
        (rights.user_id, METRIC, rights.period_start(METRIC)),
    ).fetchone()
    return max(0, limit - (row[0] if row else 0))


@router.get("", operation_id="getAssistant", responses=responses(401))
def get_assistant(
    user: CurrentUser,
    connection: Database,
    writer: Annotated[OpenRouter | None, Depends(get_writer)],
) -> AssistantState:
    rights = limits(connection, user)
    return AssistantState(
        enabled=writer is not None and _on(connection),
        left=_left(connection, rights),
        resets_at=_resets_at(rights),
    )


def ask(writer: OpenRouter, content: str) -> tuple[Proposal, Usage]:
    try:
        found, usage = writer.structured(
            PROMPT, content, schema(Proposal), max_tokens=MAX_OUTPUT_TOKENS, timeout=TIMEOUT
        )
    except ProviderError as error:
        if error.code != "provider_timeout":
            raise
        raise ProviderError("assistant_timeout", maybe_billed=True) from None
    try:
        return Proposal.model_validate(found), usage
    except ValidationError:
        raise ProviderError("rewrite_invalid", usage=usage) from None


@contextmanager
def _one_at_a_time(user: UUID) -> Iterator[None]:
    """One message for each account, and a few for the process, so that the assistant can never
    take the database connections of every other screen."""
    with _lock:
        if user in _working or len(_working) >= MOST_AT_ONCE:
            raise problem(429, "assistant_busy", "The assistant is busy. Try again in a moment.")
        _working.add(user)
    try:
        yield
    finally:
        with _lock:
            _working.discard(user)


@router.post("", operation_id="askAssistant", responses=responses(400, 401, 403, 404, 429, 503))
def ask_assistant(
    body: Message,
    user: CurrentUser,
    connection: Database,
    writer: Annotated[OpenRouter | None, Depends(get_writer)],
    guard: Annotated[SpendGuard, Depends(get_spend_guard)],
) -> AssistantReply:
    """API-17. One message of the day's limit (FR-8.5). A failure of the model gives it back."""
    if writer is None or not _on(connection):
        raise problem(503, "assistant_off", "The assistant is not switched on yet.")
    brand = own_brand(body.brand_id, user, connection)
    rights = limits(connection, user)
    with _one_at_a_time(user):
        return _answer(connection, rights, brand, body, writer, guard)


def _answer(
    connection: Connection, rights: Entitlements, brand: Brand, body: Message, writer: OpenRouter,
    guard: SpendGuard,
) -> AssistantReply:  # fmt: skip
    user = rights.user_id
    failed = connection.execute(
        "select count(*) from llm_calls where user_id = %s and purpose = %s and spend_day = %s "
        "and status = 'failed' and error_code <> all(%s)",
        (user, PURPOSE, guard.today(), ["circuit_open", "provider_paused", "provider_rate_limit"]),
    ).fetchone()
    if failed and failed[0] >= MOST_FAILURES:
        raise problem(
            429, "assistant_paused",
            "The assistant failed several times today. Ask the team instead. It starts again at "
            "00:00 UTC.",
        )  # fmt: skip
    # Never from the client: a repeated key would be a free message.
    key = f"assistant:{uuid4()}"
    try:
        with connection.transaction():
            rights.use(connection, METRIC, key=key)
    except HTTPException as refusal:
        if refusal.status_code not in (402, 429):
            raise
        # FR-8.5 asks for 429 and the reset time, also where a bigger plan has more messages.
        raise problem(
            429, "limit_reached",
            f"You used the {rights.limit(METRIC)} messages of today. New ones start at 00:00 UTC. "
            "You can still ask the team.",
        ) from None  # fmt: skip

    if rules.asks_for_promise(body.message):
        return AssistantReply(
            answer=rules.NO_PROMISE, link=_link("results"), ticket_id=None,
            left=_left(connection, rights),
        )  # fmt: skip
    if rules.asks_for_person(body.message):
        return _to_team(connection, rights, body, "wants_person")

    try:
        facts = contexts.build(connection, rights, brand, body.module)
        proposal, _ = guard.paid(
            lambda: ask(writer, contexts.render(facts, body.earlier, body.message)),
            usage_of=lambda reply: reply[1],
            payer=Payer(user, brand.id),
            purpose=PURPOSE,
            provider=writer.provider,
            model=writer.model,
            highest_cost=highest_cost(writer),
        )
    except Exception as failure:
        connection.execute("select private.release_allowance(%s, %s, %s)", (user, METRIC, key))
        if isinstance(failure, SpendCapReachedError):
            raise problem(
                429, "spend_cap_reached", "The assistant is paused for today. Ask the team instead."
            ) from None
        if isinstance(failure, ProviderError):
            raise problem(
                503, "assistant_failed",
                "The assistant did not answer. This message was not counted. Try again, or ask "
                "the team.",
            ) from None  # fmt: skip
        raise
    if proposal.outcome != "answered":
        return _to_team(connection, rights, body, proposal.outcome)
    refused = rules.refuse(proposal.answer, facts)
    if refused is not None:
        log.warning("assistant_answer_refused", reason=refused, prompt=PROMPT_VERSION)
        return _to_team(connection, rights, body, "cannot_answer")
    return AssistantReply(
        answer=proposal.answer.strip(), link=_link(proposal.screen), ticket_id=None,
        left=_left(connection, rights),
    )  # fmt: skip


def _link(screen: str) -> Link | None:
    found = LINKS.get(screen)
    return Link(title=found[0], href=found[1]) if found else None


def _to_team(
    connection: Connection, rights: Entitlements, body: Message, why: str
) -> AssistantReply:
    """BR-33: a ticket instead of a guess. The status is on the Help page."""
    start = "" if why == "wants_person" else "I can't answer that from your measured data. "
    ticket: UUID | None = None
    try:
        ticket = support.open_ticket(
            connection, rights.user_id, body.message, brand_id=body.brand_id,
            context=[{"reason": why, "screen": body.module}],
        )  # fmt: skip
        said = "I passed your question to the Kyro team. The answer appears on the Help page."
    except support.TooManyTicketsError:
        said = "The team already has several questions from you today. Add to one on the Help page."
    return AssistantReply(
        answer=start + said, link=Link(title="Help", href="/help"), ticket_id=ticket,
        left=_left(connection, rights),
    )  # fmt: skip
