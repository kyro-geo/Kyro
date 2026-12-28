"""Stages 1 to 4 on stored data: load the brand's pages and answers, diagnose, and keep the tasks
(FR-4.1, FR-4.10). Run by the worker after a crawl and after the answers of a week; safe to run
twice. Calls no paid service and uses no credits (BR-32)."""

from collections.abc import Callable
from typing import Any
from uuid import UUID

import psycopg
import structlog
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from kyro_api.crawler.embed import Embedder
from kyro_api.improve.diagnose import (
    DIAGNOSIS_VERSION,
    Coverage,
    LostPrompt,
    PageData,
    PassageData,
    PlannedTask,
    coverages,
    plan,
)
from kyro_api.topic_gaps import parse_vector

log = structlog.stdlib.get_logger(__name__)
Connection = psycopg.Connection[Any]

# The brand's pages as its latest readable crawl stored them.
_PAGES = """
select p.id, p.url, coalesce(p.title, '') as title, coalesce(p.text, '') as text,
  p.questions, d.http_status, coalesce(d.word_count, 0) as word_count, d.flags
from pages p
join page_diagnostics d on d.page_id = p.id and d.crawl_id = %(crawl)s
where p.brand_id = %(brand)s and p.competitor_id is null and p.gone_at is null
order by p.depth nulls last, p.url
"""
_PASSAGES = """
select s.id, s.page_id, s.heading_path, s.text, s.embedding::text as vector
from passages s join pages p on p.id = s.page_id
where s.brand_id = %(brand)s and s.removed_at is null and s.embedding is not null
  and p.competitor_id is null and p.gone_at is null
order by s.page_id, s.position
"""
_COMPETITOR_VECTORS = """
select s.embedding::text from passages s join pages p on p.id = s.page_id
join competitors k on k.id = p.competitor_id and k.status = 'active'
where s.brand_id = %(brand)s and s.removed_at is null and s.embedding is not null
  and p.gone_at is null
"""
# For each active question: the latest week it was answered, how many engines answered, whether
# any named the brand, and which tracked competitors they named.
_ANSWERS = """
with latest as (
  select distinct on (r.prompt_id, r.engine) r.id, r.prompt_id
  from probe_runs r
  where r.brand_id = %(brand)s and r.status = 'succeeded' and r.spot_check_id is null
  order by r.prompt_id, r.engine, r.week desc, r.run_no desc
)
select q.id, q.text, count(l.id) as answers,
  coalesce(bool_or(m.is_own), false) as named,
  coalesce(array_agg(distinct k.name) filter (where k.name is not null), '{}') as rivals
from prompts q
left join latest l on l.prompt_id = q.id
left join mentions m on m.run_id = l.id
left join competitors k on k.id = m.competitor_id
where q.brand_id = %(brand)s and q.status = 'active'
group by q.id, q.text order by q.created_at, q.id
"""


def _latest_crawl(connection: Connection, brand_id: UUID) -> tuple[UUID, bool] | None:
    row = connection.execute(
        "select id, cardinality(blocked_bots) > 0 from crawls where brand_id = %s "
        "and competitor_id is null and status in ('succeeded', 'partial') "
        "order by created_at desc limit 1",
        (brand_id,),
    ).fetchone()
    return (row[0], bool(row[1])) if row else None


def load_pages(connection: Connection, brand_id: UUID, crawl_id: UUID) -> list[PageData]:
    values = {"brand": brand_id, "crawl": crawl_id}
    with connection.cursor(row_factory=dict_row) as cursor:
        rows = cursor.execute(_PAGES, values).fetchall()
        passages = cursor.execute(_PASSAGES, values).fetchall()
    by_page: dict[UUID, list[PassageData]] = {}
    for p in passages:
        by_page.setdefault(p["page_id"], []).append(
            PassageData(p["id"], tuple(p["heading_path"]), p["text"], parse_vector(p["vector"]))
        )
    return [
        PageData(
            id=row["id"], url=row["url"], title=row["title"], text=row["text"],
            http_status=row["http_status"], word_count=row["word_count"], flags=row["flags"],
            passages=by_page.get(row["id"], []),
            questions=[(q, a) for q, a in row["questions"]],
        )
        for row in rows
    ]  # fmt: skip


def diagnose_brand(connection: Connection, brand_id: UUID, embed: Callable[[], Embedder]) -> int:
    """Counts again and keeps the tasks. Returns how many tasks the diagnosis wants."""
    latest = _latest_crawl(connection, brand_id)
    if latest is None:
        _record(connection, brand_id, None, 0, 0)
        return 0
    crawl_id, site_blocked = latest
    pages = load_pages(connection, brand_id, crawl_id)
    with connection.cursor(row_factory=dict_row) as cursor:
        asked = cursor.execute(_ANSWERS, {"brand": brand_id}).fetchall()
    rivals = [
        parse_vector(text)
        for (text,) in connection.execute(_COMPETITOR_VECTORS, {"brand": brand_id})
    ]
    vectors = embed()([row["text"] for row in asked]) if asked else []
    covered = coverages(pages, [(row["id"], v) for row, v in zip(asked, vectors, strict=True)],
                        rivals)  # fmt: skip
    lost = [
        LostPrompt(row["id"], row["text"], row["answers"], tuple(sorted(row["rivals"])))
        for row in asked
        if row["answers"] > 0 and not row["named"]
    ]
    tasks = plan(pages, lost, covered, site_blocked)
    with connection.transaction():
        _save_coverage(connection, brand_id, covered, {prompt.id for prompt in lost})
        _save_tasks(connection, brand_id, tasks, {page.id for page in pages})
        _record(connection, brand_id, crawl_id, len(lost), len(tasks))
    log.info("brand_diagnosed", pages=len(pages), lost=len(lost), tasks=len(tasks))
    return len(tasks)


def _record(
    connection: Connection, brand_id: UUID, crawl_id: UUID | None, lost: int, tasks: int
) -> None:
    connection.execute(
        """
        insert into diagnosis_runs (brand_id, crawl_id, lost_prompts, tasks, config_version)
        values (%s, %s, %s, %s, %s)
        on conflict (brand_id) do update set crawl_id = excluded.crawl_id,
          lost_prompts = excluded.lost_prompts, tasks = excluded.tasks,
          config_version = excluded.config_version, computed_at = now()
        """,
        (brand_id, crawl_id, lost, tasks, DIAGNOSIS_VERSION),
    )


def _save_coverage(
    connection: Connection, brand_id: UUID, covered: dict[UUID, Coverage], lost: set[UUID]
) -> None:
    connection.execute("delete from prompt_coverage where brand_id = %s", (brand_id,))
    with connection.cursor() as cursor:
        cursor.executemany(
            "insert into prompt_coverage (brand_id, prompt_id, page_id, passage_id, similarity, "
            "competitor_similarity, lost) values (%s, %s, %s, %s, %s, %s, %s)",
            [
                (brand_id, prompt_id, found.page_id, found.passage_id, found.similarity,
                 found.competitor_similarity, prompt_id in lost)
                for prompt_id, found in covered.items()
            ],
        )  # fmt: skip


def _save_tasks(
    connection: Connection, brand_id: UUID, tasks: list[PlannedTask], read: set[UUID]
) -> None:
    """New tasks open; known ones get the new evidence and priority but keep their status. A
    technical fix whose flag is gone after a crawl is done: the re-crawl saw it live (BR-34)."""
    for task in tasks:
        connection.execute(
            """
            insert into tasks (brand_id, module, source, kind, title, target_url, page_id,
                               prompt_id, passage_id, priority, why, dedupe_key)
            values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            on conflict (brand_id, dedupe_key) do update set title = excluded.title,
              target_url = excluded.target_url, page_id = excluded.page_id,
              prompt_id = excluded.prompt_id, passage_id = excluded.passage_id,
              priority = excluded.priority, why = excluded.why, kind = excluded.kind
            """,
            (brand_id, task.module, task.source, task.kind, task.title, task.target_url,
             task.page_id, task.prompt_id, task.passage_id, task.priority, Jsonb(task.why),
             task.dedupe_key),
        )  # fmt: skip
    wanted = [task.dedupe_key for task in tasks if task.kind == "technical"]
    # Only pages that this crawl read again: a page that is gone was not fixed.
    cleared = connection.execute(
        """
        with fixed as (
          select id, status from tasks where brand_id = %s and kind = 'technical'
            and status in ('open', 'in_progress') and not dedupe_key = any(%s)
            and page_id = any(%s) for update
        )
        update tasks t set status = 'done' from fixed where t.id = fixed.id
        returning t.id, fixed.status
        """,
        (brand_id, wanted, list(read)),
    ).fetchall()
    for task_id, before in cleared:
        connection.execute(
            "insert into task_events (brand_id, task_id, from_status, to_status, actor, detail) "
            "values (%s, %s, %s, 'done', 'system', %s)",
            (brand_id, task_id, before, Jsonb({"reason": "fixed_on_recrawl"})),
        )


def measured_since_diagnosis(connection: Connection, batch: int = 200) -> list[UUID]:
    """Brands whose answers are newer than their last diagnosis, or never diagnosed."""
    return [
        brand_id
        for (brand_id,) in connection.execute(
            """
            select r.brand_id from probe_runs r
            where r.status = 'succeeded' and r.answered_at > now() - interval '8 days'
            group by r.brand_id
            having max(r.answered_at) > coalesce(
              (select computed_at from diagnosis_runs d where d.brand_id = r.brand_id),
              '-infinity')
            limit %s
            """,
            (batch,),
        )
    ]
