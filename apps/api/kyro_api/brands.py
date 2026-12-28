"""Setting up a brand: address, profile, questions, first measurement (UC-2, FR-2.1, FR-2.2).

Plan limits come from the entitlement service (BR-46). Without billing (Phase 8), accounts are on
Free unless the team gives them a subscription or an override.
"""

import hashlib
from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID, uuid4

import psycopg
from fastapi import APIRouter, Depends, Path
from psycopg.rows import dict_row
from pydantic import BaseModel, ConfigDict, Field, field_validator

from kyro_api import jobs, terms
from kyro_api.auth import CurrentUser
from kyro_api.billing.plans import claim_free_scan, fit_questions, release_free_scans
from kyro_api.countries import COUNTRY_CODES
from kyro_api.crawler.crawl import site_domain
from kyro_api.crawler.network import FetchError
from kyro_api.crawler.progress import CrawlProgress, progress_of
from kyro_api.db import Database, read_as_user, user_transaction
from kyro_api.entitlements import FREE_SCAN, Entitlements, load
from kyro_api.errors import problem, responses
from kyro_api.human_check import HumanCheckDep
from kyro_api.measure.questions import Suggestion, is_branded, normalized, stage_of, suggest
from kyro_api.measure.run import current_week, queue_week
from kyro_api.measure.schedule import WEEKLY, usable_engines
from kyro_api.settings import Settings, get_settings
from kyro_api.text import is_plain, text_key

# The Free plan's engine, Gemini, is off until Q-003 is answered, so Phase 1 asks ChatGPT.
STALE_CRAWL = "20 minutes"  # Longer than any crawl job may run.
REVIEW = "question_review"  # Free asks the recommended questions as they are (FR-2.12).

router = APIRouter(prefix="/api/brands", tags=["brands"])
Queue = Annotated[jobs.Queue, Depends(jobs.get_queue)]
Connection = psycopg.Connection[Any]


class Input(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    @field_validator("*")
    @classmethod
    def storable(cls, value: Any) -> Any:
        for text in value if isinstance(value, list) else [value]:
            if isinstance(text, str) and not is_plain(text):
                raise ValueError("Use one line of plain text.")
        return value


Year = Annotated[int, Field(ge=1000, le=2100)]
Service = Annotated[str, Field(min_length=2, max_length=100)]


class Details(Input):
    """The first step's optional details (FR-2.1). An empty one is left to the scan."""

    name: str | None = Field(default=None, min_length=1, max_length=200)
    city: str | None = Field(default=None, min_length=1, max_length=100)
    country: str | None = None
    services: list[Service] = Field(default=[], max_length=10)
    customers: str | None = Field(default=None, min_length=1, max_length=200)
    founded_year: Year | None = None
    known_competitors: list[Annotated[str, Field(min_length=2, max_length=200)]] = Field(
        default=[], max_length=10
    )

    @field_validator("country")
    @classmethod
    def known_country(cls, value: str | None) -> str | None:
        return _known_country(value)


def _known_country(value: str | None) -> str | None:
    if value is not None and value not in COUNTRY_CODES:
        raise ValueError("Unknown country.")
    return value


class NewBrand(Input):
    url: str = Field(min_length=1, max_length=2048)
    # "Back" in the setup of this brand: it is replaced while it was never measured. Without it,
    # a one-brand plan replaces its brand in setup, and a plan with more brands adds one (D-093).
    replaces: UUID | None = None
    # Cloudflare Turnstile's answer. Asked for before a free scan, not on a paid plan (D-113).
    human_proof: str | None = Field(default=None, max_length=2048)
    # For accounts that never saw the sign-up form (Google, GitHub): the terms, accepted in setup.
    accept_terms: bool = False
    details: Details | None = None


class Profile(Input):
    name: str = Field(min_length=1, max_length=200)
    category: str = Field(min_length=2, max_length=100)
    city: str | None = Field(default=None, max_length=100)
    country: str | None = None
    aliases: list[Annotated[str, Field(min_length=2, max_length=200)]] = Field(
        default=[], max_length=10
    )
    services: list[Service] | None = Field(default=None, max_length=10)  # None keeps them.

    @field_validator("country")
    @classmethod
    def known_country(cls, value: str | None) -> str | None:
        return _known_country(value)


QuestionText = Annotated[str, Field(min_length=5, max_length=300)]


class NewQuestion(Input):
    text: QuestionText
    topic: str | None = Field(default=None, min_length=1, max_length=100)


class Questions(Input):
    questions: list[QuestionText | NewQuestion] = Field(min_length=1, max_length=200)


class CrawlStatus(BaseModel):
    status: Literal["queued", "running", "succeeded", "partial", "failed"]
    error_code: str | None
    page_limit: int
    pages_read: int
    excluded_paths: list[str]
    skipped: dict[str, str]
    robots_reachable: bool | None
    finished_at: datetime | None
    # Only while it runs, and only when the queue's store can be read (D-145).
    progress: CrawlProgress | None = None


class Brand(BaseModel):
    id: UUID
    domain: str
    name: str | None
    category: str | None
    city: str | None
    country: str | None
    aliases: list[str]
    services: list[str]
    customers: str | None
    founded_year: int | None
    known_competitors: list[str]
    status: Literal["setup", "active", "archived"]
    # False while the steps after the first measurement are open (FR-2.14).
    setup_finished: bool
    # True when every answer is older than the plan's history (BR-49, D-139).
    results_hidden: bool
    crawl: CrawlStatus | None


class Question(BaseModel):
    id: UUID
    text: str
    topic: str | None
    own: bool  # Written by the owner, not chosen from Kyro's suggestions.
    status: Literal["suggested", "active", "paused"]
    is_branded: bool
    pinned: bool  # Pinned questions can be re-run at once with a spot-check (FR-2.12, FR-2.16).
    # Added during this week: asked weekly, and scored, from this Monday (BR-22, D-118).
    counts_from: date | None


class Idea(BaseModel):
    text: str
    topic: str


class QuestionList(BaseModel):
    questions: list[Question]
    # In setup: Kyro's other suggestions, which the owner may choose instead. They are not stored
    # and do not count (D-116).
    ideas: list[Idea]
    limit: int
    can_measure: bool  # False when this server has no engine to ask.
    can_edit: bool  # False on Free: the recommended questions are asked as they are (FR-2.12).


def limits(connection: Connection, user: UUID) -> Entitlements:
    return load(connection, user)


def questions_elsewhere(connection: Connection, user: UUID, brand_id: UUID) -> int:
    """Tracked questions of the account's other brands: on Agency, brands share one pool
    (BR-47). Takes a lock for the account's questions until the transaction ends, so two brands
    cannot fill the pool at the same time. Works with the customer's rights.

    Lock order: this lock first, then the brand's row (_lock_setup). Never the other way round."""
    connection.execute(
        "select pg_advisory_xact_lock(hashtextextended('questions:' || %s, 0))", (str(user),)
    )
    row = connection.execute(
        "select count(*) from prompts p join brands b on b.id = p.brand_id "
        "where b.user_id = %s and b.archived_at is null and b.id <> %s "
        "and p.status in ('suggested', 'active')",
        (user, brand_id),
    ).fetchone()
    return int(row[0]) if row else 0


_BRAND = """
select b.id, b.domain, b.name, b.category, b.city, b.country, b.aliases, b.status,
  b.services, b.customers, b.founded_year, b.known_competitors,
  b.setup_finished_at is not null as setup_finished,
  -- An active brand always has runs, so none in sight means that they are too old for the plan.
  b.status = 'active' and not exists (select from probe_runs r where r.brand_id = b.id)
    as results_hidden,
  (select jsonb_build_object(
     'id', c.id, 'status', c.status, 'error_code', c.error_code, 'page_limit', c.page_limit,
     'pages_read', (select count(*) from page_diagnostics d where d.crawl_id = c.id),
     'excluded_paths', c.excluded_paths, 'skipped', c.skipped,
     'robots_reachable', c.robots_reachable, 'finished_at', c.finished_at)
   from crawls c where c.brand_id = b.id and c.competitor_id is null
   order by c.created_at desc limit 1) as crawl
from brands b where b.archived_at is null
"""


def own_brand(brand_id: Annotated[UUID, Path()], user: CurrentUser, connection: Database) -> Brand:
    """404 for another account's brand too, so nobody can find out which ones exist."""
    rows = read_as_user(connection, user, _BRAND + " and b.id = %s", (brand_id,))
    if not rows:
        raise problem(404, "brand_not_found", "We can't find this brand.")
    return _brand(rows[0])


def _brand(row: dict[str, Any]) -> Brand:
    brand = Brand.model_validate(row)
    if brand.crawl and brand.crawl.status == "running":
        brand.crawl.progress = progress_of(row["crawl"]["id"])
    return brand


OwnBrand = Annotated[Brand, Depends(own_brand)]


@router.get("", operation_id="listBrands", responses=responses(401, 403))
def list_brands(user: CurrentUser, connection: Database) -> list[Brand]:
    rows = read_as_user(connection, user, _BRAND + " order by b.created_at")
    return [_brand(row) for row in rows]


@router.post(
    "",
    status_code=201,
    operation_id="createBrand",
    responses=responses(400, 401, 402, 403, 409, 429, 503),
)
def create_brand(
    body: NewBrand, user: CurrentUser, connection: Database, queue: Queue, person: HumanCheckDep
) -> Brand:
    """API-48. Starts reading the site. Repeating the same address returns the same brand."""
    try:
        domain = site_domain(body.url)
    except FetchError:
        raise problem(
            400, "invalid_url", "Enter the address of a public website, such as example.com."
        ) from None
    if not body.accept_terms and not terms.accepted(connection, user):
        raise problem(
            409, "terms_not_accepted", "Accept the Terms and the Privacy Policy to continue."
        )
    plan = limits(connection, user)
    if plan.source in FREE_SCAN:
        person(body.human_proof)  # Before the lock: it asks Cloudflare.
    crawl_id = None
    with connection.transaction():
        # One change at a time for each account, so two clicks cannot pass the limit together.
        connection.execute("select private.lock_account(%s)", (user,))
        if body.accept_terms:
            terms.accept(connection, user)
        live = connection.execute(
            "select id, domain, status from brands where user_id = %s and archived_at is null",
            (user,),
        ).fetchall()
        brand_id = next((id for id, known, _ in live if known == domain), None)
        if brand_id is None:
            # "Back" in the setup: an address that was never measured can be replaced.
            unused = [
                id
                for id, _, status in live
                if status == "setup"
                and (id == body.replaces if body.replaces else plan.limit("brands") == 1)
            ]
            plan.require_room("brands", len(live) - len(unused), code="brand_limit")
            connection.execute(
                "update brands set status = 'archived', archived_at = now() "
                "where id = any(%s) and status = 'setup'",
                (unused,),
            )
            if plan.source in FREE_SCAN:
                release_free_scans(connection, user, unused)
                refused = claim_free_scan(connection, user, domain)
                if refused:
                    raise problem(402, *refused, required_plan="starter")
            row = connection.execute(
                "insert into brands (user_id, domain) values (%s, %s) returning id", (user, domain)
            ).fetchone()
            assert row is not None  # noqa: S101
            brand_id = row[0]
            crawl_id = _new_crawl(connection, user, brand_id, "setup", plan)
        if body.details:
            _save_details(connection, brand_id, body.details)
    if crawl_id:
        _send_crawl(connection, queue, crawl_id)
    return own_brand(brand_id, user, connection)


def _save_details(connection: Connection, brand_id: UUID, details: Details) -> None:
    """Before the scan, which fills only what is empty. An emptied box is left to it again, but a
    name or place that the owner confirmed later in the setup is not wiped."""
    connection.execute(
        "update brands set name = coalesce(%s, name), city = coalesce(%s, city), "
        "country = coalesce(%s, country), services = %s, customers = %s, founded_year = %s, "
        "known_competitors = %s where id = %s and status = 'setup'",
        (
            details.name, details.city, details.country, details.services, details.customers,
            details.founded_year, details.known_competitors, brand_id,
        ),
    )  # fmt: skip


def _new_crawl(
    connection: Connection, user: UUID, brand_id: UUID, trigger: str, plan: Entitlements
) -> UUID:
    crawl_id = uuid4()
    # For the account, not the brand: changing the address must not give new scans.
    row = connection.execute(
        "select private.use_allowance(%s, 'website_scan', '', %s, 1, %s, %s)",
        (
            user,
            datetime.now(UTC).date(),
            (plan.limit("scans_per_brand_day") or 0) * (plan.limit("brands") or 0),
            str(crawl_id),
        ),
    ).fetchone()
    if not (row and row[0]):
        raise problem(429, "scan_limit", "You have used today's scans. Try again tomorrow.")
    connection.execute(
        "insert into crawls (id, brand_id, trigger, page_limit) values (%s, %s, %s, %s)",
        (crawl_id, brand_id, trigger, plan.limit("pages_per_scan")),
    )
    return crawl_id


def _send_crawl(connection: Connection, queue: Queue, crawl_id: UUID) -> None:
    try:
        queue(jobs.CRAWL, str(crawl_id))
    except jobs.QueueUnavailableError:
        connection.execute(
            "update crawls set status = 'failed', error_code = 'queue_unavailable', "
            "finished_at = now() where id = %s",
            (crawl_id,),
        )
        # The scan did not happen, so it does not count.
        connection.execute(
            "select private.release_allowance(b.user_id, 'website_scan', c.id::text) "
            "from crawls c join brands b on b.id = c.brand_id where c.id = %s",
            (crawl_id,),
        )


@router.get("/{brand_id}", operation_id="getBrand", responses=responses(401, 403, 404))
def get_brand(brand: OwnBrand) -> Brand:
    return brand


@router.get("/{brand_id}/crawl", operation_id="getCrawl", responses=responses(401, 403, 404))
def get_crawl(brand: OwnBrand) -> CrawlStatus:
    """API-2."""
    if brand.crawl is None:
        raise problem(404, "never_scanned", "This site has not been scanned yet.")
    return brand.crawl


@router.post(
    "/{brand_id}/crawl",
    status_code=202,
    operation_id="startCrawl",
    responses=responses(401, 403, 404, 409, 429),
)
def start_crawl(brand: OwnBrand, user: CurrentUser, connection: Database, queue: Queue) -> Brand:
    """API-1's action for an existing brand: read the site again."""
    with connection.transaction():
        connection.execute("select private.lock_account(%s)", (user,))
        connection.execute(
            "update crawls set status = 'failed', error_code = 'interrupted', finished_at = now() "
            "where brand_id = %s and competitor_id is null and status in ('queued', 'running') "
            "and coalesce(started_at, created_at) < now() - %s::interval",
            (brand.id, STALE_CRAWL),
        )
        active = connection.execute(
            "select from crawls where brand_id = %s and competitor_id is null "
            "and status in ('queued', 'running')",
            (brand.id,),
        ).fetchone()
        if active is not None:
            raise problem(409, "already_scanning", "We are already reading this site.")
        crawl_id = _new_crawl(connection, user, brand.id, "manual", limits(connection, user))
    _send_crawl(connection, queue, crawl_id)
    return own_brand(brand.id, user, connection)


@router.put(
    "/{brand_id}/profile", operation_id="saveProfile", responses=responses(401, 403, 404, 409)
)
def save_profile(
    body: Profile,
    brand: OwnBrand,
    user: CurrentUser,
    connection: Database,
    queue: Queue,
) -> Brand:
    """The owner checks what Kyro found. The first questions are made from it."""
    plan = limits(connection, user)
    names = [body.name, *body.aliases]
    services = brand.services if body.services is None else body.services
    with user_transaction(connection, user):
        elsewhere = questions_elsewhere(connection, user, brand.id)
        room = max(0, (plan.limit("questions") or 0) - elsewhere)
        _lock_setup(connection, brand.id)
        connection.execute(
            "update brands set name = %s, category = %s, city = %s, country = %s, aliases = %s, "
            "services = %s where id = %s",
            (
                body.name, body.category, body.city or None, body.country, body.aliases, services,
                brand.id,
            ),
        )  # fmt: skip
        _save_facts(connection, brand, services)
        offer_changed = (brand.category, brand.city, brand.country, brand.services) != (
            body.category,
            body.city or None,
            body.country,
            services,
        )
        own = connection.execute(
            "select source from prompts where brand_id = %s and status = 'suggested'", (brand.id,)
        ).fetchall()
        # New suggestions, unless the owner has already worked on the list.
        if not own or (offer_changed and all(source == "suggested" for (source,) in own)):
            suggestions = suggest(body.category, body.city, body.country, services)
            _replace(connection, brand.id, suggestions[: min(room, _fair_share(plan))], names)
        else:
            kept = connection.execute(
                "select id, text from prompts where brand_id = %s and status = 'suggested'",
                (brand.id,),
            ).fetchall()
            with connection.cursor() as cursor:
                cursor.executemany(
                    "update prompts set is_branded = %s where id = %s",
                    [(is_branded(text, names), id) for id, text in kept],
                )
    _refresh_readiness(queue, brand.id)
    return own_brand(brand.id, user, connection)


def _save_facts(connection: Connection, brand: Brand, services: list[str]) -> None:
    """What the owner typed goes to the evidence store as owner-provided information (FR-2.1): it
    is all that generated text may state besides the site itself (BR-25)."""
    facts = []
    if services:
        facts.append(f"Services: {', '.join(services)}.")
    if brand.customers:
        facts.append(f"Customers: {brand.customers.rstrip('.')}.")
    if brand.founded_year:
        facts.append(f"Founded in {brand.founded_year}.")
    keys = [text_key(fact) for fact in facts]
    # Only the setup writes facts in these forms, and only before the first measurement.
    connection.execute(
        "update evidence_items set deleted_at = now() where brand_id = %s and source = 'user' "
        "and deleted_at is null and text_key <> all(%s) "
        "and (text ~ '^(Services|Customers): ' or text ~ '^Founded in [0-9]{4}[.]$')",
        (brand.id, keys),
    )
    for fact, key in zip(facts, keys, strict=True):
        connection.execute(
            "insert into evidence_items (brand_id, source, text, text_key) "
            "values (%s, 'user', %s, %s) on conflict (brand_id, text_key) "
            "where text_key is not null do update set deleted_at = null",
            (brand.id, fact, key),
        )


def _fair_share(plan: Entitlements) -> int:
    """How many questions are chosen at first. Brands share one pool on Agency (BR-47), so a new
    brand takes its part of it; the owner may choose more while the pool has room."""
    return (plan.limit("questions") or 0) // max(1, plan.limit("brands") or 1)


def _lock_setup(connection: Connection, brand_id: UUID) -> None:
    """Refuses when the questions have been asked: the results belong to them (D-027)."""
    row = connection.execute(
        "select status from brands where id = %s for no key update", (brand_id,)
    ).fetchone()
    if row is None or row[0] != "setup":
        raise problem(
            409,
            "already_measured",
            "These questions have been asked. Editing them comes in a later version.",
        )


def _replace(
    connection: Connection,
    brand_id: UUID,
    questions: Sequence[Suggestion | NewQuestion],
    names: list[str],
) -> None:
    """Keep the rows of unchanged questions, remove the others, add the new ones. Each kind is sent
    together: one trip to the database for each question passed the web app's 10 seconds (D-145)."""
    wanted = {normalized(question.text): question for question in questions}
    known = dict(
        connection.execute(
            "select normalized_text, id from prompts where brand_id = %s and status = 'suggested'",
            (brand_id,),
        ).fetchall()
    )
    connection.execute(
        "update prompts set status = 'removed' where id = any(%s)",
        ([id for text, id in known.items() if text not in wanted],),
    )
    changed, added = [], []
    for key, question in wanted.items():
        text = question.text
        ours = isinstance(question, Suggestion)
        stage = question.stage if isinstance(question, Suggestion) else stage_of(text)
        if key in known:
            changed.append((text, question.topic, is_branded(text, names), known[key]))
        else:
            source = "suggested" if ours else "user"
            branded = is_branded(text, names)
            added.append((brand_id, text, question.topic, key, stage, branded, source))
    with connection.cursor() as cursor:
        cursor.executemany(
            "update prompts set text = %s, topic = %s, is_branded = %s where id = %s", changed
        )
        cursor.executemany(
            "insert into prompts (brand_id, text, topic, normalized_text, funnel_stage, "
            "is_branded, source, created_at) "
            "values (%s, %s, %s, %s, %s, %s, %s, clock_timestamp())",
            added,
        )


def _refresh_readiness(queue: Queue, brand_id: UUID) -> None:
    try:
        queue(jobs.READINESS, str(brand_id))
    except jobs.QueueUnavailableError:
        pass  # It is calculated again when the questions are saved or the site is read.


@router.get("/{brand_id}/prompts", operation_id="listPrompts", responses=responses(401, 403, 404))
def list_prompts(
    brand: OwnBrand,
    user: CurrentUser,
    connection: Database,
    settings: Annotated[Settings, Depends(get_settings)],
) -> QuestionList:
    rights = limits(connection, user)
    pool = rights.limit("questions") or 0
    with user_transaction(connection, user), connection.cursor(row_factory=dict_row) as cursor:
        elsewhere = questions_elsewhere(connection, user, brand.id)
        rows = cursor.execute(
            "select id, text, topic, source = 'user' as own, status, is_branded, pinned, "
            "case when weekly_from > %s then weekly_from end as counts_from "
            "from prompts where brand_id = %s and status <> 'removed' order by created_at, id",
            (current_week(connection, brand.id), brand.id),
        ).fetchall()
    if brand.status == "setup" and not rights.allows(REVIEW):
        # Only what will be asked: a trial that ended during setup can leave more (D-138).
        rows = [row for row in rows if row["status"] != "paused"][:pool]
    listed = {normalized(row["text"]) for row in rows}
    return QuestionList(
        questions=[Question.model_validate(row) for row in rows],
        ideas=[
            Idea(text=s.text, topic=s.topic)
            for s in (_suggestions(brand) if brand.status == "setup" else [])
            if normalized(s.text) not in listed
        ],
        # What this brand may use: on Agency, the pool minus the other brands' questions.
        limit=max(0, pool - elsewhere),
        can_measure=bool(engines_for(connection, user, settings)),
        can_edit=rights.allows(REVIEW),
    )


def _suggestions(brand: Brand) -> list[Suggestion]:
    if not brand.category:
        return []
    return suggest(brand.category, brand.city, brand.country, brand.services)


def engines_for(connection: Connection, user: UUID, settings: Settings) -> list[str]:
    """The plan's engines whose terms were read and whose key exists (FR-2.6)."""
    return usable_engines(connection, limits(connection, user), settings)


@router.put(
    "/{brand_id}/prompts",
    operation_id="savePrompts",
    responses=responses(401, 402, 403, 404, 409),
)
def save_prompts(
    body: Questions,
    brand: OwnBrand,
    user: CurrentUser,
    connection: Database,
    queue: Queue,
    settings: Annotated[Settings, Depends(get_settings)],
) -> QuestionList:
    """Replaces the list before the first measurement. Free asks the recommended questions, so
    choosing others and writing your own start on Starter (FR-2.12)."""
    rights = limits(connection, user)
    rights.require(REVIEW)
    asked = [NewQuestion(text=q) if isinstance(q, str) else q for q in body.questions]
    wanted = len({normalized(question.text) for question in asked})
    ours = {normalized(s.text): s for s in _suggestions(brand)}
    with user_transaction(connection, user):
        elsewhere = questions_elsewhere(connection, user, brand.id)
        rights.require_room("questions", elsewhere, wanted, code="question_limit")
        _lock_setup(connection, brand.id)
        names = [name for name in (brand.name, *brand.aliases) if name]
        # A chosen suggestion keeps its topic and stage; the rest is the owner's own.
        chosen = [
            replace(ours[key], text=q.text) if (key := normalized(q.text)) in ours else q
            for q in asked
        ]
        _replace(connection, brand.id, chosen, names)
    _refresh_readiness(queue, brand.id)
    return list_prompts(brand, user, connection, settings)


@router.post(
    "/{brand_id}/measure",
    status_code=202,
    operation_id="startMeasurement",
    responses=responses(401, 402, 403, 404, 409, 429, 503),
)
def start_measurement(
    brand: OwnBrand,
    user: CurrentUser,
    connection: Database,
    queue: Queue,
    settings: Annotated[Settings, Depends(get_settings)],
) -> Brand:
    """The first measurement: every question on every usable engine of the plan. Pressed again,
    Free asks only what failed in its one measurement; a weekly plan asks this week's runs that
    are missing or failed, never a second run of one already answered (FR-2.8, D-045)."""
    engines = engines_for(connection, user, settings)
    if not engines:
        raise problem(
            503, "engine_unavailable", "Measuring is not switched on yet. Your setup is saved."
        )
    with connection.transaction():
        # The account's questions, then the account, as in reconcile. A plan that ended a moment ago
        # may have left more questions than the plan in force asks.
        questions_elsewhere(connection, user, brand.id)
        # The account, as in create_brand: together they could pass the limit of one brand.
        connection.execute("select private.lock_account(%s)", (user,))
        fit_questions(connection, user, limits(connection, user).limit("questions"))
        # Then the brand, as for editing, so the list cannot change while it is sent. "No key": the
        # worker can still save answers for this brand.
        row = connection.execute(
            "select name, category from brands where id = %s and archived_at is null "
            "for no key update",
            (brand.id,),
        ).fetchone()
        if row is None:
            raise problem(404, "brand_not_found", "We can't find this brand.")
        if not all(row):
            raise problem(409, "profile_missing", "Check your business details first.")
        activated = [
            str(id)
            for (id,) in connection.execute(
                "update prompts set status = 'active', activated_at = now() "
                "where brand_id = %s and status = 'suggested' returning id",
                (brand.id,),
            ).fetchall()
        ]
        if activated:
            # First runs of new questions are counted for the account each month, so a brand that
            # is deleted and added again cannot start a new first measurement each time (D-093).
            # A retry for the same brand and questions counts once.
            rights = limits(connection, user)
            digest = hashlib.sha256(",".join(sorted(activated)).encode()).hexdigest()[:32]
            rights.use(connection, "first_runs_month", key=f"first:{digest}", amount=len(activated))
        # The first measurement asks every question on every engine of the plan at once; then the
        # weekly schedule takes over (FR-2.8). Again: only what failed or was lost is sent.
        started = connection.execute(
            "select max(week) from probe_runs where brand_id = %s and spot_check_id is null",
            (brand.id,),
        ).fetchone()
        weekly = limits(connection, user).allows(WEEKLY)
        week = (not weekly and started and started[0]) or current_week(connection, brand.id)
        runs = [run for engine in engines for run in queue_week(connection, brand.id, engine, week)]
        if not runs and not (started and started[0]):
            raise problem(409, "no_questions", "Add at least one question first.")
        connection.execute("update brands set status = 'active' where id = %s", (brand.id,))
    for number, run in enumerate(runs):
        try:
            queue(jobs.MEASURE, str(run))
        except jobs.QueueUnavailableError:
            # Shown as failed, with a button to ask them again.
            connection.execute(
                "update probe_runs set error_code = 'queue_unavailable', status = "
                "case when status = 'queued' then 'failed' else status end "
                "where id = any(%s) and parsed_at is null",
                (runs[number:],),
            )
            break
    return own_brand(brand.id, user, connection)


@router.post(
    "/{brand_id}/setup/finish",
    operation_id="finishSetup",
    responses=responses(401, 403, 404, 409),
)
def finish_setup(brand: OwnBrand, user: CurrentUser, connection: Database) -> Brand:
    """The last step (FR-2.14). Pressed again, it changes nothing."""
    if brand.status == "setup":
        raise problem(409, "not_measured", "Start the first measurement before you finish.")
    with user_transaction(connection, user):
        connection.execute(
            "update brands set setup_finished_at = now() "
            "where id = %s and setup_finished_at is null",
            (brand.id,),
        )
    return own_brand(brand.id, user, connection)
