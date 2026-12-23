"""Off-Site drafts: create, edit and re-check (FR-7.4, API-37, BR-25, BR-38, BR-46, FT-104,
D-090).

A new draft counts 1 against the plan's monthly Off-Site drafts through the entitlement service,
in the transaction that saves it, under the account's lock: a refusal or a failure saves nothing
and counts nothing. The same draft asked for again in the cycle (same kind, target, language and
pasted text) is returned without counting. No credit is used. Editing a draft re-runs its checks
and counts nothing. There is no send, post or submit action (BR-38).
"""

import hashlib
from dataclasses import dataclass
from datetime import date
from typing import Annotated, Any, Literal
from uuid import UUID

import psycopg
from fastapi import APIRouter, Path, Response
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field, ValidationInfo, field_validator

from kyro_api.auth import CurrentUser
from kyro_api.blog.generation import _names
from kyro_api.blog.pack import live_evidence
from kyro_api.brands import Brand, Input, OwnBrand, limits
from kyro_api.db import Database, user_transaction
from kyro_api.entitlements import Entitlements
from kyro_api.errors import problem, responses
from kyro_api.offsite import drafting, replies, review_requests
from kyro_api.offsite.drafting import MAX_BODY, BrandFacts, Kind, Language
from kyro_api.offsite.reddit import cited_threads
from kyro_api.offsite.reviews import cited_platforms
from kyro_api.offsite.routes import current_gaps

router = APIRouter(prefix="/api/brands/{brand_id}/offsite", tags=["offsite"])
Connection = psycopg.Connection[Any]
METRIC = "offsite_drafts_month"
RECENT_REPLIES = 50  # The duplicate check compares with this many recent replies (90 days).
DAILY_REDDIT = "reddit_drafts_per_brand_day"  # Per brand (BR-39): a pace, not a quota.
DraftId = Annotated[UUID, Path()]
COUNTRY_NAMES = {"PK": "Pakistan", "AE": "United Arab Emirates", "SA": "Saudi Arabia",
                 "GB": "United Kingdom", "US": "United States"}  # fmt: skip


class DraftAllowance(BaseModel):
    drafts_limit: int | None  # None: no limit. 0: drafting is not on the plan.
    drafts_used: int
    period_start: date
    # The cheapest plan that drafts, when this one does not (Free).
    required_plan: str | None
    required_plan_name: str | None


class DraftCheck(BaseModel):
    id: str
    label: str
    passed: bool
    detail: str | None


class OffsiteDraft(BaseModel):
    id: UUID
    kind: Kind
    target: str
    language: Language
    body: str
    checks: list[DraftCheck]
    ready: bool  # Every check passed. Copy before that needs the owner to accept it (UC-29).
    reused: bool  # The same draft was asked for again this cycle: nothing was counted.
    # Shown above the text, for example "Based on the thread title: read the thread first".
    note: str | None = None
    allowance: DraftAllowance


# Urdu text joins letters with these; they are not control characters.
_JOINERS = str.maketrans("", "", "\u200c\u200d")


class _Text(Input):
    @field_validator("*")
    @classmethod
    def storable(cls, value: Any, info: ValidationInfo) -> Any:  # type: ignore[override]
        """Replaces `Input.storable`: a draft and a pasted comment may hold line breaks and
        tabs, and Urdu joiners; no field holds other control characters."""
        if not isinstance(value, str):
            return value
        value = value.replace("\r\n", "\n")
        allowed = value.translate(_JOINERS)
        if info.field_name in ("body", "paste"):
            allowed = allowed.replace("\n", "").replace("\t", "")
        if not allowed.isprintable():
            raise ValueError("Use plain text.")
        return value


class NewOffsiteDraft(_Text):
    section: Literal["gap", "thread", "review"]
    target: str = Field(min_length=3, max_length=300)
    language: Language = "en"
    paste: str = Field(default="", max_length=2000)


class EditedOffsiteDraft(_Text):
    body: str = Field(min_length=1, max_length=MAX_BODY)


def allowance(connection: Connection, rights: Entitlements) -> DraftAllowance:
    start = rights.period_start(METRIC)
    row = connection.execute(
        "select coalesce(sum(amount), 0)::int from usage_events where user_id = %s "
        "and metric = %s and scope = '' and period_start = %s and released_at is null",
        (rights.user_id, METRIC, start),
    ).fetchone()
    limit = rights.limit(METRIC)
    bigger = None
    if limit == 0:
        bigger = next((p for p in rights.catalog if p.rank > rights.plan.rank
                       and p.limits.get(METRIC, 0) != 0), None)  # fmt: skip
    return DraftAllowance(
        drafts_limit=limit, drafts_used=row[0] if row else 0, period_start=start,
        required_plan=bigger.id if bigger else None,
        required_plan_name=bigger.name if bigger else None,
    )  # fmt: skip


def _facts(brand: Brand) -> BrandFacts:
    return BrandFacts(
        name=brand.name or brand.domain, category=brand.category or "", city=brand.city,
        country=COUNTRY_NAMES.get(brand.country or ""), domain=brand.domain,
    )  # fmt: skip


def _checks(
    connection: Connection,
    brand: Brand,
    kind: Kind,
    body: str,
    context: dict[str, Any],
    draft_id: UUID | None = None,
) -> list[drafting.Check]:
    """Read with the owner's rights (RLS). Only live evidence the owner owns counts. `context`
    is what the draft was made from: its questions, and a review platform's name and domains."""
    evidence = live_evidence(connection, brand.id, external=False)
    names = _names(connection, brand.id, [], list(context.get("questions", [])))
    if kind == "review_request":
        return review_requests.request_checks(body, evidence, _facts(brand),
                                              str(context.get("platform", "")),
                                              list(context.get("domains", [])))  # fmt: skip
    if kind != "reddit_reply":
        return drafting.listing_checks(body, evidence, _facts(brand), names)
    others = [r[0] for r in connection.execute(
        "select body from drafts where brand_id = %s and kind = 'reddit_reply' "
        "and id is distinct from %s and created_at > now() - interval '90 days' "
        "order by created_at desc limit %s", (brand.id, draft_id, RECENT_REPLIES),
    ).fetchall()]  # fmt: skip
    return replies.reply_checks(body, evidence, _facts(brand), names, others)


def _status(checks: list[drafting.Check]) -> str:
    return "ready" if drafting.ready(checks) else "draft"


def _out(
    row: tuple[Any, ...], checks: list[drafting.Check], reused: bool, left: DraftAllowance
) -> OffsiteDraft:
    draft_id, kind, target, language, body, context = row
    return OffsiteDraft(
        id=draft_id, kind=kind, target=target, language=language, body=body,
        checks=[DraftCheck(id=c.id, label=c.label, passed=c.passed, detail=c.detail)
                for c in checks],
        ready=drafting.ready(checks), reused=reused, note=(context or {}).get("note"),
        allowance=left,
    )  # fmt: skip


@router.get("/allowance", operation_id="getOffsiteAllowance", responses=responses(401, 403, 404))
def get_allowance(brand: OwnBrand, user: CurrentUser, connection: Database) -> DraftAllowance:
    """FR-7.4: the drafts left this month, shown in every workspace."""
    return allowance(connection, limits(connection, user))


def _existing(
    connection: Connection, brand_id: UUID, source: str, language: str, digest: str, period: date
) -> tuple[Any, ...] | None:
    return connection.execute(
        "select id, kind, source_key, language, body, context from drafts where brand_id = %s "
        "and source_key = %s and language = %s and input_hash = %s and period_start = %s",
        (brand_id, source, language, digest, period),
    ).fetchone()


@dataclass(frozen=True)
class _Planned:
    kind: Kind
    url: str  # The page to open: the cited page or thread.
    text: str
    checks: list[drafting.Check]
    context: dict[str, Any]


def _plan_gap(
    connection: Connection, user: UUID, brand: Brand, body: NewOffsiteDraft, shown: int | None
) -> _Planned:
    _, found = current_gaps(connection, user, brand.id)
    gap = next((g for g in (found if shown is None else found[:shown]) if g.key == body.target),
               None)  # fmt: skip
    if gap is None:
        raise problem(404, "gap_not_found", "This source is not a citation gap this week.")
    kind: Kind = "outreach" if gap.kind in ("media", "video") else "listing"
    # Questions name the businesses cited instead; their names are not facts about the brand.
    questions = [drafting.without_names(q, gap.cited_for) for q in gap.questions]
    with user_transaction(connection, user):
        evidence = live_evidence(connection, brand.id, external=False)
        facts = drafting.pick_facts(evidence, [*questions, brand.category or "", brand.city or ""])
        text = (drafting.outreach(_facts(brand), facts, questions[0] if questions else None)
                if kind == "outreach" else drafting.listing(_facts(brand), facts))  # fmt: skip
        context: dict[str, Any] = {"questions": questions}
        checks = _checks(connection, brand, kind, text, context)
    return _Planned(kind, gap.example_url, text, checks, context)


def _plan_reply(
    connection: Connection, user: UUID, brand: Brand, body: NewOffsiteDraft
) -> _Planned:
    """FR-7.8: from the thread title and question, or the comment the owner pasted. The pasted
    text is data: it only picks which of the owner's own facts are relevant."""
    _, found = cited_threads(connection, user, brand.id)
    thread = next((t for t in found if t.key == body.target), None)
    if thread is None:
        raise problem(404, "thread_not_found", "AI did not cite this thread in the latest week.")
    questions = list(thread.questions)
    about = [thread.title, *questions, body.paste, brand.category or "", brand.city or ""]
    with user_transaction(connection, user):
        evidence = live_evidence(connection, brand.id, external=False)
        facts = drafting.pick_facts(evidence, about)
        text = replies.reply(_facts(brand), facts, body.language)
        checks = _checks(connection, brand, "reddit_reply", text, {"questions": questions})
    note = replies.TITLE_NOTE if replies.based_on_title(body.paste) else None
    return _Planned("reddit_reply", thread.url, text, checks,
                    {"questions": questions, "note": note})  # fmt: skip


def _plan_review(
    connection: Connection, user: UUID, brand: Brand, body: NewOffsiteDraft
) -> _Planned:
    """FR-7.2: a message the owner sends to real customers, asking for an honest review."""
    _, found = cited_platforms(connection, user, brand.id)
    platform = next((p for p in found if p.key == body.target), None)
    if platform is None:
        raise problem(
            404, "platform_not_found", "AI did not cite this platform in the latest week."
        )
    text = review_requests.request(_facts(brand), platform.name, body.language)
    context = {"questions": [], "platform": platform.name, "domains": list(platform.domains),
               "note": "Send it yourself to customers who really used your service."}  # fmt: skip
    with user_transaction(connection, user):
        checks = _checks(connection, brand, "review_request", text, context)
    return _Planned("review_request", platform.example_url, text, checks, context)


def _used(connection: Connection, rights: Entitlements, metric: str, scope: str) -> int:
    row = connection.execute(
        "select coalesce(sum(amount), 0)::int from usage_events where user_id = %s "
        "and metric = %s and scope = %s and period_start = %s and released_at is null",
        (rights.user_id, metric, scope, rights.period_start(metric)),
    ).fetchone()
    return row[0] if row else 0


@router.post(
    "/drafts",
    operation_id="createOffsiteDraft",
    status_code=201,
    responses=responses(401, 402, 403, 404, 409, 429),
)
def create_draft(
    body: NewOffsiteDraft,
    brand: OwnBrand,
    user: CurrentUser,
    connection: Database,
    response: Response,
) -> OffsiteDraft:
    """API-37. Free: 402 with the plan that drafts. At the monthly cap: 402 with the next plan,
    or 429 where no plan has more (FT-104). Reddit replies also keep to a daily pace per brand
    (429). The draft asked for again this cycle is returned uncounted, even after its source
    stopped being cited."""
    rights = limits(connection, user)
    if rights.limit(METRIC) == 0:
        rights.require_room(METRIC, 0, 1, code="draft_limit")
    if body.section == "gap" and (body.language != "en" or body.paste):
        # Listing and outreach templates exist in English only in this version, and use no
        # pasted text: either would make the same draft again and count it twice.
        raise problem(400, "not_supported", "Listings and outreach notes are drafted in English.")
    parts = [body.section, body.target]
    if body.section == "review" and body.paste:
        raise problem(400, "not_supported", "A review request uses no pasted text.")
    if body.section == "thread":
        parts += [body.language, body.paste.strip()]
    elif body.section == "review":
        parts += [body.language]
    digest = hashlib.sha256("\x1f".join(parts).encode()).hexdigest()
    period = rights.period_start(METRIC)
    with user_transaction(connection, user):
        old = _existing(connection, brand.id, body.target, body.language, digest, period)
        if old is not None:
            response.status_code = 200
            checks = _checks(connection, brand, old[1], old[4], old[5], old[0])
    if old is not None:
        return _out(old, checks, True, allowance(connection, rights))
    if body.section == "gap":
        planned = _plan_gap(connection, user, brand, body, rights.limit("offsite_gaps_shown"))
    elif body.section == "review":
        planned = _plan_review(connection, user, brand, body)
    else:
        planned = _plan_reply(connection, user, brand, body)
    if any(c.id == "duplicate" and not c.passed for c in planned.checks):
        # The same facts make the same reply: say so, and count nothing (BR-39).
        raise problem(
            409,
            "duplicate_reply",
            "This reply would repeat one you drafted already. "
            "Paste the comment you are answering so the reply fits this thread.",
        )
    saved: tuple[Any, ...] | None = None
    with connection.transaction():
        connection.execute("select private.lock_account(%s)", (user,))
        existing = _existing(connection, brand.id, body.target, body.language, digest, period)
        if existing is None:
            rights.require_room(METRIC, _used(connection, rights, METRIC, ""), 1,
                                code="draft_limit")  # fmt: skip
            key = f"offsite_draft:{brand.id}:{digest}:{period}"
            if planned.kind == "reddit_reply":
                scope = str(brand.id)
                used = _used(connection, rights, DAILY_REDDIT, scope)
                rights.require_room(DAILY_REDDIT, used, 1, code="reddit_daily_limit")
                rights.use(connection, DAILY_REDDIT, key=key, scope=scope)
            rights.use(connection, METRIC, key=key)
            # `target` keeps the page to open; `source_key` is the API's target.
            saved = connection.execute(
                "insert into drafts (brand_id, kind, target, language, body, checks, status, "
                "source_key, input_hash, period_start, paste, context) "
                "values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) "
                "returning id, kind, source_key, language, body, context",
                (brand.id, planned.kind, planned.url, body.language, planned.text,
                 Jsonb([c.__dict__ for c in planned.checks]), _status(planned.checks),
                 body.target, digest, period, body.paste.strip() or None,
                 Jsonb(planned.context)),
            ).fetchone()  # fmt: skip
            left = allowance(connection, rights)
    if saved is not None:
        return _out(saved, planned.checks, False, left)
    assert existing is not None  # noqa: S101  A request at the same moment saved it first.
    response.status_code = 200
    with user_transaction(connection, user):
        checks = _checks(connection, brand, existing[1], existing[4], existing[5] or {},
                         existing[0])  # fmt: skip
    return _out(existing, checks, True, allowance(connection, rights))


@router.put(
    "/drafts/{draft_id}", operation_id="editOffsiteDraft", responses=responses(401, 403, 404)
)
def edit_draft(
    body: EditedOffsiteDraft,
    brand: OwnBrand,
    user: CurrentUser,
    connection: Database,
    draft_id: DraftId,
) -> OffsiteDraft:
    """The owner's edit, checked again for free. The text is kept as the owner wrote it."""
    with user_transaction(connection, user):
        found = connection.execute(
            "select kind, context from drafts where id = %s and brand_id = %s",
            (draft_id, brand.id),
        ).fetchone()
        if found is None:
            raise problem(404, "draft_not_found", "We can't find this draft.")
        kind, context = found
        checks = _checks(connection, brand, kind, body.body, context or {}, draft_id)
    row = connection.execute(
        "update drafts set body = %s, checks = %s, status = case when status = 'used' then status "
        "else %s end where id = %s and brand_id = %s "
        "returning id, kind, source_key, language, body, context",
        (body.body, Jsonb([c.__dict__ for c in checks]),
         _status(checks), draft_id, brand.id),
    ).fetchone()  # fmt: skip
    if row is None:
        raise problem(404, "draft_not_found", "We can't find this draft.")
    return _out(row, checks, False, allowance(connection, limits(connection, user)))
