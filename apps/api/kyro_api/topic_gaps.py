"""Topic gaps, Optimize routing, shared statuses and section refresh on the Competitors page
(FR-3.3, FR-3.8, FR-3.9, BR-34, BR-44, FT-14, FT-35, FT-60, FT-80, FT-81, D-056)."""

from datetime import datetime
from typing import Annotated, Any, Literal
from urllib.parse import quote
from uuid import UUID

import psycopg
import structlog
from fastapi import APIRouter, Path
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from kyro_api import jobs
from kyro_api.auth import CurrentUser
from kyro_api.brands import Input, OwnBrand, Queue, limits
from kyro_api.db import Database, user_transaction
from kyro_api.errors import problem, responses
from kyro_api.gaps import GAPS_VERSION, Page, TooFewPagesError, find_gaps
from kyro_api.text import fold

router = APIRouter(prefix="/api/brands/{brand_id}", tags=["competitors"])
log = structlog.stdlib.get_logger(__name__)
Connection = psycopg.Connection[Any]

FEATURE = "topic_gaps"
REFRESH = "refreshes_per_section_day"
Status = Literal["open", "in_progress", "done", "verified"]

_PAGES = """
select p.id, p.competitor_id, p.url, p.title, avg(s.embedding)::text as vector
from pages p join passages s on s.page_id = p.id and s.removed_at is null
  and s.embedding is not null
where p.brand_id = %s and p.gone_at is null
  and (p.competitor_id is null or p.competitor_id in (
       select id from competitors where brand_id = p.brand_id and status = 'active'))
group by p.id order by p.competitor_id nulls first, p.url
"""


def count_gaps(connection: Connection, brand_id: UUID) -> int:
    """Replaces the brand's topic gaps with a new count from its stored pages. Safe to run again:
    the same pages give the same rows. Returns the number of gaps."""
    with connection.transaction():
        connection.execute("select from brands where id = %s for no key update", (brand_id,))
        with connection.cursor(row_factory=dict_row) as cursor:
            rows = cursor.execute(_PAGES, (brand_id,)).fetchall()
        pages = [
            Page(row["id"], row["competitor_id"], row["url"], row["title"],
                 parse_vector(row["vector"]))
            for row in rows
        ]  # fmt: skip
        own = sum(page.competitor_id is None for page in pages)
        try:
            gaps = find_gaps(pages)
            status = "counted"
        except TooFewPagesError:
            gaps, status = [], "too_few_pages"
        connection.execute("delete from topic_gaps where brand_id = %s", (brand_id,))
        for gap in gaps:
            connection.execute(
                """
                insert into topic_gaps (brand_id, topic, dedupe_key, competitor_ids, page_ids,
                                        nearest_page_id, similarity, coverage)
                values (%s, %s, %s, %s, %s, %s, %s, %s)
                on conflict (brand_id, dedupe_key) do nothing
                """,
                (brand_id, gap.topic, _key(gap.topic), list(gap.competitor_ids), list(gap.page_ids),
                 gap.nearest_own_page, gap.similarity, gap.coverage),
            )  # fmt: skip
        connection.execute(
            """
            insert into topic_gap_counts (brand_id, status, own_pages, competitor_pages,
                                          config_version)
            values (%s, %s, %s, %s, %s)
            on conflict (brand_id) do update set status = excluded.status,
              own_pages = excluded.own_pages, competitor_pages = excluded.competitor_pages,
              config_version = excluded.config_version, computed_at = now()
            """,
            (brand_id, status, own, len(pages) - own, GAPS_VERSION),
        )
    return len(gaps)


def parse_vector(text: str) -> list[float]:
    return [float(value) for value in text.strip("[]").split(",")]


def _key(topic: str) -> str:
    return f"topic:{fold(topic)[:180]}"


class TopicGap(BaseModel):
    id: UUID
    topic: str
    competitors: list[str]
    pages: list[str]  # Competitor pages in the topic, the first one names it.
    coverage: Literal["none", "partial"]
    nearest_page: str | None  # The brand's nearest page, shown for partial coverage.
    task_id: UUID | None
    status: Status | None  # Of the task that Optimize created (BR-34).


class TopicGaps(BaseModel):
    state: Literal["not_counted", "too_few_pages", "counted"]
    own_pages: int
    competitor_pages: int
    gaps: list[TopicGap]
    data_as_of: datetime | None


@router.get("/topic-gaps", operation_id="getTopicGaps", responses=responses(401, 402, 403, 404))
def get_topic_gaps(brand: OwnBrand, user: CurrentUser, connection: Database) -> TopicGaps:
    limits(connection, user).require(FEATURE)
    with user_transaction(connection, user), connection.cursor(row_factory=dict_row) as cursor:
        counted = cursor.execute(
            "select status, own_pages, competitor_pages, computed_at from topic_gap_counts "
            "where brand_id = %s",
            (brand.id,),
        ).fetchone()
        rows = cursor.execute(
            """
            select g.id, g.topic, g.coverage,
              array(select coalesce(k.name, k.domain) from unnest(g.competitor_ids) with ordinality
                    c(id, n) join competitors k on k.id = c.id and k.status = 'active'
                    order by c.n) as competitors,
              array(select p.url from unnest(g.page_ids) with ordinality x(id, n)
                    join pages p on p.id = x.id join competitors k on k.id = p.competitor_id
                    and k.status = 'active' order by x.n) as pages,
              (select url from pages where id = g.nearest_page_id) as nearest_page,
              t.id as task_id, t.status
            from topic_gaps g
            left join tasks t on t.brand_id = g.brand_id and t.dedupe_key = g.dedupe_key
            -- A smaller plan pauses competitors (D-138). Their gaps show again when they return.
            where g.brand_id = %s and exists (select from competitors k
                  where k.id = any(g.competitor_ids) and k.status = 'active')
            order by cardinality(g.page_ids) desc, g.topic
            """,
            (brand.id,),
        ).fetchall()
    gaps = [
        TopicGap(
            **row | {"nearest_page": row["nearest_page"] if row["coverage"] == "partial" else None}
        )
        for row in rows
    ]
    return TopicGaps(
        state=counted["status"] if counted else "not_counted",
        own_pages=counted["own_pages"] if counted else 0,
        competitor_pages=counted["competitor_pages"] if counted else 0,
        gaps=gaps,
        data_as_of=counted["computed_at"] if counted else None,
    )


class Routed(BaseModel):
    task_id: UUID
    status: Status
    module: Literal["blog_writer", "improve_pages"]
    target: str  # Where the web app goes next, pre-filled.


@router.post(
    "/topic-gaps/{gap_id}/optimize",
    operation_id="optimizeTopicGap",
    responses=responses(401, 402, 403, 404),
)
def optimize_topic_gap(
    brand: OwnBrand, user: CurrentUser, connection: Database, gap_id: Annotated[UUID, Path()]
) -> Routed:
    """FR-3.8: a topic gap goes to Blog Writer with the topic pre-filled. The task moves to In
    progress and leaves the open list. Repeating it returns the same task."""
    limits(connection, user).require(FEATURE)
    with connection.transaction():
        gap = connection.execute(
            "select g.topic, g.dedupe_key, array(select p.url from unnest(g.page_ids) x(id) "
            "join pages p on p.id = x.id) from topic_gaps g where g.id = %s and g.brand_id = %s",
            (gap_id, brand.id),
        ).fetchone()
        if gap is None:
            raise problem(404, "gap_not_found", "We can't find this topic gap.")
        topic, key, urls = gap
        why = [f"Covered by a competitor page: {url}" for url in urls[:3]]
        row = connection.execute(
            """
            insert into tasks (brand_id, module, source, title, priority, status, why, dedupe_key)
            values (%s, 'blog_writer', 'topic', %s, 'medium', 'in_progress', %s, %s)
            on conflict (brand_id, dedupe_key) do update set dismissed_at = null
            returning id, status, xmax = 0
            """,
            (brand.id, topic, Jsonb(why), key),
        ).fetchone()
        assert row is not None  # noqa: S101
        task_id, status, created = row
        if created:
            connection.execute(
                "insert into task_events (brand_id, task_id, from_status, to_status, actor) "
                "values (%s, %s, null, 'in_progress', 'user')",
                (brand.id, task_id),
            )
    return Routed(
        task_id=task_id, status=status, module="blog_writer",
        target=f"/blog-writer?topic={quote(topic)}&task={task_id}",
    )  # fmt: skip


class TaskStatus(Input):
    status: Literal["open", "in_progress", "done"]  # Only a measurement verifies (BR-34).


@router.patch(
    "/tasks/{task_id}", operation_id="setTaskStatus", responses=responses(401, 403, 404, 409)
)
def set_task_status(
    body: TaskStatus,
    brand: OwnBrand,
    connection: Database,
    task_id: Annotated[UUID, Path()],
) -> None:
    """The same statuses everywhere (BR-34). A verified task stays verified."""
    with connection.transaction():
        row = connection.execute(
            "select status from tasks where id = %s and brand_id = %s for update",
            (task_id, brand.id),
        ).fetchone()
        if row is None:
            raise problem(404, "task_not_found", "We can't find this task.")
        if row[0] == "verified":
            raise problem(409, "already_verified", "A later measurement verified this task.")
        if row[0] != body.status:
            connection.execute("update tasks set status = %s where id = %s", (body.status, task_id))
            connection.execute(
                "insert into task_events (brand_id, task_id, from_status, to_status, actor) "
                "values (%s, %s, %s, %s, 'user')",
                (brand.id, task_id, row[0], body.status),
            )


class Refresh(Input):
    section: Literal["competitors", "share_of_voice", "topic_gaps"]
    # The same key from a retry counts once.
    idempotency_key: str = Field(min_length=8, max_length=100, pattern=r"^[A-Za-z0-9_-]+$")


@router.post(
    "/competitors/refresh",
    status_code=202,
    operation_id="refreshCompetitorSection",
    responses=responses(401, 402, 403, 404, 429, 503),
)
def refresh_section(
    body: Refresh, brand: OwnBrand, user: CurrentUser, connection: Database, queue: Queue
) -> None:
    """FR-3.9, BR-44: two refreshes a day per section, counted in usage. Your competitors reads
    their sites again; Share of Voice and Topic gaps count the stored data again."""
    rights = limits(connection, user)
    rights.require("topic_gaps" if body.section == "topic_gaps" else "share_of_voice")
    key = f"refresh:{brand.id}:{body.section}:{body.idempotency_key}"
    with connection.transaction():
        connection.execute("select private.lock_account(%s)", (user,))
        rights.use(connection, REFRESH, key=key, scope=f"{brand.id}:{body.section}")
        crawls = []
        if body.section == "competitors":
            crawls = [
                crawl_id
                for (crawl_id,) in connection.execute(
                    """
                    insert into crawls (brand_id, competitor_id, trigger, page_limit)
                    select brand_id, id, 'manual', %s from competitors k
                    where brand_id = %s and status = 'active' and not exists (
                      select from crawls c where c.competitor_id = k.id
                        and c.status in ('queued', 'running'))
                    returning id
                    """,
                    (rights.limit("pages_per_scan") or 1, brand.id),
                )
            ]
            if not crawls:
                # Every site is already being read: nothing new to start, so it does not count.
                connection.execute(
                    "select private.release_allowance(%s, %s, %s)", (user, REFRESH, key)
                )
                return
    sent = 0
    try:
        if body.section == "competitors":
            for crawl_id in crawls:
                queue(jobs.CRAWL, str(crawl_id))
                sent += 1
        else:
            job = jobs.SHARE_OF_VOICE if body.section == "share_of_voice" else jobs.TOPIC_GAPS
            queue(job, str(brand.id))
    except jobs.QueueUnavailableError:
        connection.execute(
            "update crawls set status = 'failed', error_code = 'queue_unavailable', "
            "finished_at = now() where id = any(%s) and status = 'queued'",
            (crawls[sent:],),
        )
        if sent == 0:
            # Nothing was refreshed, so it does not count.
            connection.execute("select private.release_allowance(%s, %s, %s)", (user, REFRESH, key))
            raise problem(
                503, "queue_unavailable", "We could not start the refresh. Try again."
            ) from None
