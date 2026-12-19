"""Your competitors (FR-3.1, BR-4, BR-6, API-13, D-054).

Chips for the competitors the owner tracks, suggestions from the businesses that stored answers
named, and the Add competitor box with its counter against the plan. Competitors are measured from
the brand's own answers, so they add no probe cost; their sites are read for the topic gaps
(FR-3.3) with the same robots and network rules as the brand's own site (BR-4).
"""

from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

import structlog
from fastapi import APIRouter, Path
from psycopg.rows import dict_row
from pydantic import BaseModel, Field

from kyro_api import jobs
from kyro_api.auth import CurrentUser
from kyro_api.brands import Input, OwnBrand, Queue, limits
from kyro_api.crawler.crawl import site_domain
from kyro_api.crawler.network import FetchError
from kyro_api.db import Database, user_transaction
from kyro_api.errors import problem, responses
from kyro_api.text import fold, position

router = APIRouter(prefix="/api/brands/{brand_id}", tags=["competitors"])
log = structlog.stdlib.get_logger(__name__)

METRIC = "competitors_per_brand"
SUGGESTION_WEEKS = 8  # Suggestions come from the answers of the last 8 weeks.
MOST_SUGGESTIONS = 10
# Names that answers give but that are not businesses competing with the owner: directories, maps,
# marketplaces, social and media sites. They belong in Off-Site (FR-3.4, FR-7.1). A list in
# configuration, not a classifier (D-054); Off-Site (Phase 11) will refine it.
NOT_COMPETITORS = frozenset(
    fold(name)
    for name in (
        "Google", "Google Maps", "Google Business Profile", "Yelp", "Facebook", "Instagram",
        "LinkedIn", "YouTube", "TikTok", "X", "Twitter", "Reddit", "Quora", "Wikipedia",
        "Tripadvisor", "Trustpilot", "Yellow Pages", "Justdial", "Clutch", "Glassdoor", "Indeed",
        "Rozee", "Rozee.pk", "OLX", "Daraz", "Amazon", "eBay", "Etsy", "Foodpanda", "Careem",
        "Marham", "oladoc", "Sehat", "Zameen", "Zameen.com", "Graana", "PakWheels", "Dawn",
        "The Express Tribune", "Geo News", "ProPakistani", "Forbes", "Bloomberg", "BBC",
    )
)  # fmt: skip


class CompetitorCrawl(BaseModel):
    status: Literal["queued", "running", "succeeded", "partial", "failed"]
    error_code: str | None
    pages_read: int
    finished_at: datetime | None


class Competitor(BaseModel):
    id: UUID
    name: str | None
    domain: str
    aliases: list[str]
    source: Literal["user", "suggested"]
    crawl: CompetitorCrawl | None


class Suggestion(BaseModel):
    """A business that answers named, with how many answers named it. Never a guess: every
    suggestion comes from stored answers."""

    name: str
    answers: int


class CompetitorList(BaseModel):
    competitors: list[Competitor]
    suggestions: list[Suggestion]
    limit: int | None  # None means no limit.
    answers: int  # Answers the suggestions were counted from.


class NewCompetitor(Input):
    name: str = Field(min_length=2, max_length=200)
    url: str = Field(min_length=1, max_length=2048)
    # Three letters at least: a short alias such as "AI" would be found in unrelated answers.
    aliases: list[Annotated[str, Field(min_length=3, max_length=200)]] = Field(
        default=[], max_length=5
    )
    source: Literal["user", "suggested"] = "user"


class Rejection(Input):
    name: str = Field(min_length=1, max_length=200)


_COMPETITORS = """
select k.id, k.name, k.domain, k.aliases, k.source,
  (select jsonb_build_object(
     'status', c.status, 'error_code', c.error_code, 'finished_at', c.finished_at,
     'pages_read', (select count(*) from page_diagnostics d where d.crawl_id = c.id))
   from crawls c where c.brand_id = k.brand_id and c.competitor_id = k.id
   order by c.created_at desc limit 1) as crawl
from competitors k where k.brand_id = %s and k.status = 'active'
order by k.created_at, k.id
"""

# Names in the first scheduled answers of the last weeks that are not the owner's own.
_NAMED = """
select m.name, r.id as run_id from probe_runs r join prompts p on p.id = r.prompt_id
join mentions m on m.run_id = r.id and not m.is_own
where r.brand_id = %(brand)s and r.run_no = 1 and r.spot_check_id is null
  and r.status = 'succeeded' and r.week > current_date - %(days)s::int and not p.is_branded
"""
_ANSWERS = """
select count(*) from probe_runs r join prompts p on p.id = r.prompt_id
where r.brand_id = %(brand)s and r.run_no = 1 and r.spot_check_id is null
  and r.status = 'succeeded' and r.parsed_at is not null
  and r.week > current_date - %(days)s::int and not p.is_branded
"""


def _names(row: dict[str, Any]) -> set[str]:
    return {fold(name) for name in [row["name"] or "", *row["aliases"], row["domain"]]} - {""}


@router.get("/competitors", operation_id="listCompetitors", responses=responses(401, 403, 404))
def list_competitors(brand: OwnBrand, user: CurrentUser, connection: Database) -> CompetitorList:
    """Free shows the suggestions too, with a limit of 0: Kyro keeps them for an upgrade."""
    days = {"brand": brand.id, "days": SUGGESTION_WEEKS * 7}
    with user_transaction(connection, user), connection.cursor(row_factory=dict_row) as cursor:
        tracked = cursor.execute(_COMPETITORS, (brand.id,)).fetchall()
        named = cursor.execute(_NAMED, days).fetchall()
        answers = cursor.execute(_ANSWERS, days).fetchone()
        rejected = {
            row["name_key"]
            for row in cursor.execute(
                "select name_key from competitor_rejections where brand_id = %s", (brand.id,)
            )
        }
    own = {fold(name) for name in [brand.name or "", *brand.aliases, brand.domain]}
    known = set().union(*(_names(row) for row in tracked)) if tracked else set()
    skip = own | known | rejected | NOT_COMPETITORS
    counts: dict[str, tuple[str, set[UUID]]] = {}
    for row in named:
        key = fold(row["name"])
        if key and key not in skip:
            counts.setdefault(key, (row["name"], set()))[1].add(row["run_id"])
    suggestions = sorted(
        (Suggestion(name=name, answers=len(runs)) for name, runs in counts.values()),
        key=lambda s: (-s.answers, s.name.casefold()),
    )[:MOST_SUGGESTIONS]
    return CompetitorList(
        competitors=[Competitor.model_validate(row) for row in tracked],
        suggestions=suggestions,
        limit=limits(connection, user).limit(METRIC),
        answers=int(answers["count"]) if answers else 0,
    )


@router.post(
    "/competitors",
    status_code=201,
    operation_id="addCompetitor",
    responses=responses(400, 401, 402, 403, 404, 409),
)
def add_competitor(
    body: NewCompetitor, brand: OwnBrand, user: CurrentUser, connection: Database, queue: Queue
) -> Competitor:
    """Adds a competitor, or adds a removed one again with its history (FR-3.1). The same address
    twice returns the competitor that is there. Its site is read once, now."""
    try:
        domain = site_domain(body.url)
    except FetchError:
        raise problem(
            400, "invalid_url", "Enter the address of a public website, such as example.com."
        ) from None
    if domain == brand.domain:
        raise problem(400, "own_site", "This is your own website.")
    own = [fold(name) for name in [brand.name or "", *brand.aliases]]
    if any(
        position(name, typed) is not None for name in own for typed in [body.name, *body.aliases]
    ):
        # Every answer that names the owner would also count for this competitor (D-054).
        raise problem(
            400, "name_overlaps_yours", "This name is part of your own name. Use its full name."
        )
    rights = limits(connection, user)
    crawl_id = None
    with connection.transaction():
        connection.execute("select private.lock_account(%s)", (user,))
        existing = connection.execute(
            "select id, status from competitors where brand_id = %s and domain = %s",
            (brand.id, domain),
        ).fetchone()
        renamed = False
        if existing is not None and existing[1] == "active":
            # Adding it again with another name or aliases renames it; counts follow (D-055).
            # Aliases left out of the request are kept, so a retry or a bare name never wipes them.
            competitor_id = existing[0]
            aliases = body.aliases if "aliases" in body.model_fields_set else None
            renamed = bool(
                connection.execute(
                    "update competitors set name = %s, aliases = coalesce(%s, aliases) "
                    "where id = %s "
                    "and (name, aliases) is distinct from (%s, coalesce(%s, aliases)) returning id",
                    (body.name, aliases, competitor_id, body.name, aliases),
                ).fetchone()
            )
        else:
            (used,) = connection.execute(  # type: ignore[misc]
                "select count(*) from competitors where brand_id = %s and status = 'active'",
                (brand.id,),
            ).fetchone()
            rights.require_room(METRIC, int(used), code="competitor_limit")
            (competitor_id,) = connection.execute(  # type: ignore[misc]
                """
                insert into competitors (brand_id, domain, name, aliases, source)
                values (%s, %s, %s, %s, %s)
                on conflict (brand_id, domain) do update set status = 'active',
                  name = excluded.name, aliases = excluded.aliases, source = excluded.source
                returning id
                """,
                (brand.id, domain, body.name, body.aliases, body.source),
            ).fetchone()
            connection.execute(
                "delete from competitor_rejections where brand_id = %s and name_key = %s",
                (brand.id, fold(body.name)),
            )
            # A competitor removed and added again while its first read is still queued or
            # running keeps that read: a second one would break crawls_one_active_per_site.
            active = connection.execute(
                "select id from crawls where brand_id = %s and competitor_id = %s"
                " and status in ('queued', 'running')",
                (brand.id, competitor_id),
            ).fetchone()
            if active is None:
                (crawl_id,) = connection.execute(  # type: ignore[misc]
                    "insert into crawls (brand_id, competitor_id, trigger, page_limit) "
                    "values (%s, %s, 'manual', %s) returning id",
                    (brand.id, competitor_id, rights.limit("pages_per_scan") or 1),
                ).fetchone()
            else:
                renamed = True  # Counted again in the stored answers, as after a rename.
    if crawl_id is not None:
        _send_crawl(connection, queue, crawl_id)
    if crawl_id is not None or renamed:
        _recount(queue, brand.id)
    return _one(connection, user, brand.id, competitor_id)


def _recount(queue: Queue, brand_id: UUID) -> None:
    """Share of Voice counts the competitor in the stored answers of recent weeks (D-055)."""
    try:
        queue(jobs.SHARE_OF_VOICE, str(brand_id))
    except jobs.QueueUnavailableError:
        # Refresh on the Share of Voice section counts it again (FR-3.9).
        log.warning("share_of_voice_not_queued")


def _send_crawl(connection: Database, queue: Queue, crawl_id: UUID) -> None:
    try:
        queue(jobs.CRAWL, str(crawl_id))
    except jobs.QueueUnavailableError:
        # The competitor stays tracked; the chip shows that its site was not read.
        connection.execute(
            "update crawls set status = 'failed', error_code = 'queue_unavailable', "
            "finished_at = now() where id = %s",
            (crawl_id,),
        )


def _one(connection: Database, user: UUID, brand_id: UUID, competitor_id: UUID) -> Competitor:
    with user_transaction(connection, user), connection.cursor(row_factory=dict_row) as cursor:
        rows = cursor.execute(_COMPETITORS, (brand_id,)).fetchall()
    row = next((row for row in rows if row["id"] == competitor_id), None)
    if row is None:
        raise problem(404, "competitor_not_found", "We can't find this competitor.")
    return Competitor.model_validate(row)


@router.delete(
    "/competitors/{competitor_id}",
    status_code=204,
    operation_id="removeCompetitor",
    responses=responses(401, 403, 404),
)
def remove_competitor(
    brand: OwnBrand,
    user: CurrentUser,
    connection: Database,
    queue: Queue,
    competitor_id: Annotated[UUID, Path()],
) -> None:
    """Stops tracking. Its Share of Voice history is kept and continues if it is added again."""
    with connection.transaction():
        row = connection.execute(
            "update competitors set status = 'removed' where id = %s and brand_id = %s "
            "and status <> 'removed' returning id",
            (competitor_id, brand.id),
        ).fetchone()
    if row is None:
        raise problem(404, "competitor_not_found", "We can't find this competitor.")
    try:
        # Its pages no longer count in the topic gaps.
        queue(jobs.TOPIC_GAPS, str(brand.id))
    except jobs.QueueUnavailableError:
        log.warning("topic_gaps_not_queued")


@router.post(
    "/competitor-suggestions/reject",
    status_code=204,
    operation_id="rejectSuggestion",
    responses=responses(400, 401, 403, 404),
)
def reject_suggestion(body: Rejection, brand: OwnBrand, connection: Database) -> None:
    """The name is not suggested again. Adding it as a competitor later is still possible."""
    key = fold(body.name)
    if not key:
        raise problem(400, "invalid_name", "Enter the name to hide.")
    with connection.transaction():
        connection.execute(
            "insert into competitor_rejections (brand_id, name_key) values (%s, %s) "
            "on conflict do nothing",
            (brand.id, key[:200]),
        )
