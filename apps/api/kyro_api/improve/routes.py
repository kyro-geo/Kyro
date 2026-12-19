"""Improve Pages, stages 1 to 4 on the API: diagnostics, tasks, Fix first and Optimize routing
(FR-4.1, FR-4.10, Algorithm 12, API-23, API-24, FT-25, FT-61, FT-82). No credits are used here
(BR-32), and Free sees the diagnosis (view only)."""

import hashlib
from datetime import datetime
from typing import Annotated, Any, Literal
from urllib.parse import quote
from uuid import UUID

import psycopg
from fastapi import APIRouter, Query
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pydantic import BaseModel

from kyro_api.auth import CurrentUser
from kyro_api.brands import Input, OwnBrand, limits
from kyro_api.db import Database, user_transaction
from kyro_api.entitlements import PART
from kyro_api.errors import problem, responses
from kyro_api.improve.diagnose import COVERS, Finding, findings
from kyro_api.improve.store import load_pages
from kyro_api.text import fold

router = APIRouter(prefix="/api/brands/{brand_id}", tags=["improve"])
Connection = psycopg.Connection[Any]
FEATURE = "improve_diagnosis"
Priority = Literal["high", "medium", "low"]
Status = Literal["open", "in_progress", "done", "verified"]


class Check(BaseModel):
    id: str
    tier: int
    label: str
    passed: bool
    blocking: bool
    detail: str


class PageDiagnosis(BaseModel):
    id: UUID
    url: str
    title: str
    readable: bool  # No blocking flag: an assistant can read it.
    checks: list[Check]
    open_tasks: int
    priority: Priority | None  # The highest open task on the page.


class Diagnostics(BaseModel):
    state: Literal["not_crawled", "diagnosed"]
    pages: list[PageDiagnosis]
    pages_read: int
    data_as_of: datetime | None


class Task(BaseModel):
    id: UUID
    module: Literal["improve_pages", "blog_writer", "page_builder", "off_site"]
    kind: str | None
    source: str
    title: str
    target_url: str | None
    page_id: UUID | None
    prompt_id: UUID | None
    passage_id: UUID | None
    priority: Priority
    status: Status
    why: list[str]
    created_at: datetime
    job_id: UUID | None = None  # The task's latest rewrite, if any.
    change_set_id: UUID | None = None  # Its change set, once the owner made one.


class Routed(BaseModel):
    task_id: UUID
    status: Status
    module: Literal["blog_writer", "improve_pages"]
    target: str  # Where the web app goes next.


def _check(finding: Finding) -> Check:
    return Check(**{k: getattr(finding, k) for k in Check.model_fields})


@router.get("/diagnostics", operation_id="getDiagnostics", responses=responses(401, 402, 403, 404))
def get_diagnostics(brand: OwnBrand, user: CurrentUser, connection: Database) -> Diagnostics:
    """API-23: every check of every page the latest crawl read, with zero credits (FR-4.10)."""
    limits(connection, user).require(FEATURE, PART)
    with user_transaction(connection, user):
        crawl = connection.execute(
            "select id, cardinality(blocked_bots) > 0, finished_at from crawls "
            "where brand_id = %s and competitor_id is null and status in ('succeeded', 'partial') "
            "order by created_at desc limit 1",
            (brand.id,),
        ).fetchone()
        if crawl is None:
            return Diagnostics(state="not_crawled", pages=[], pages_read=0, data_as_of=None)
        pages = load_pages(connection, brand.id, crawl[0])
        open_tasks = {
            row[0]: (row[1], row[2])
            for row in connection.execute(
                "select page_id, count(*), "
                "min(case priority when 'high' then 0 when 'medium' then 1 "
                "else 2 end) from tasks where brand_id = %s "
                "and module = 'improve_pages' and status in ('open', 'in_progress') "
                "and dismissed_at is null and page_id is not null group by page_id",
                (brand.id,),
            )
        }
    out = []
    for page in pages:
        checks = findings(page, bool(crawl[1]))
        count, rank = open_tasks.get(page.id, (0, None))
        out.append(PageDiagnosis(
            id=page.id, url=page.url, title=page.title, checks=[_check(c) for c in checks],
            readable=not any(c.blocking and not c.passed for c in checks), open_tasks=count,
            priority=None if rank is None else ("high", "medium", "low")[rank],
        ))  # fmt: skip
    out.sort(key=lambda p: (p.priority is None, ("high", "medium", "low").index(p.priority)
                            if p.priority else 3, p.url))  # fmt: skip
    return Diagnostics(
        state="diagnosed", pages=out, pages_read=sum(p.readable for p in out), data_as_of=crawl[2]
    )


_TASKS = """
select t.id, t.module, t.kind, t.source, t.title, t.target_url, t.page_id, t.prompt_id,
  t.passage_id, t.priority, t.status, t.why, t.created_at, job.id as job_id,
  (select e.change_set_id from edits e where e.job_id = job.id and e.change_set_id is not null
   limit 1) as change_set_id
from tasks t
left join lateral (select j.id from opt_jobs j where j.task_id = t.id
                   order by j.created_at desc, j.id desc limit 1) job on true
where t.brand_id = %(brand)s and t.dismissed_at is null and t.module = any(%(modules)s)
  and (%(priority)s::text is null or t.priority = %(priority)s)
order by t.status in ('done', 'verified'),
  case t.priority when 'high' then 0 when 'medium' then 1 else 2 end, t.created_at, t.id
"""


@router.get("/opt-tasks", operation_id="listOptTasks", responses=responses(401, 402, 403, 404))
def list_tasks(
    brand: OwnBrand,
    user: CurrentUser,
    connection: Database,
    priority: Annotated[Priority | None, Query()] = None,
) -> list[Task]:
    """API-24: Improve Pages tasks, open ones first, High before Medium before Low."""
    limits(connection, user).require(FEATURE, PART)
    values = {"brand": brand.id, "modules": ["improve_pages"], "priority": priority}
    with user_transaction(connection, user), connection.cursor(row_factory=dict_row) as cursor:
        return [Task.model_validate(row) for row in cursor.execute(_TASKS, values)]


@router.get("/fix-first", operation_id="getFixFirst", responses=responses(401, 403, 404))
def fix_first(brand: OwnBrand, user: CurrentUser, connection: Database) -> list[Task]:
    """The dashboard's Fix first: the three highest open tasks of any module."""
    values = {"brand": brand.id, "modules": ["improve_pages", "blog_writer", "off_site"],
              "priority": None}  # fmt: skip
    with user_transaction(connection, user), connection.cursor(row_factory=dict_row) as cursor:
        rows = cursor.execute(_TASKS, values).fetchall()
    return [Task.model_validate(r) for r in rows if r["status"] in ("open", "in_progress")][:3]


class Route(Input):
    source: Literal["prompt", "claim", "scan", "fix_first"]
    id: str  # A question, a claim or a task ID, or the ID of a Website Scan check.


def _target(module: str, task_id: UUID, topic: str) -> str:
    if module == "blog_writer":
        return f"/blog-writer?topic={quote(topic)}&task={task_id}"
    return f"/improve?task={task_id}"


def _start(
    connection: Connection,
    brand_id: UUID,
    *,
    module: str,
    source: str,
    kind: str,
    title: str,
    key: str,
    why: list[str],
    priority: Priority,
    page_id: UUID | None = None,
    target_url: str | None = None,
    prompt_id: UUID | None = None,
    passage_id: UUID | None = None,
) -> tuple[UUID, Status]:
    """Creates or reuses the task and moves it to In progress (Algorithm 12, line 6)."""
    row = connection.execute(
        """
        insert into tasks (brand_id, module, source, kind, title, target_url, page_id, prompt_id,
                           passage_id, priority, status, why, dedupe_key)
        values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'in_progress', %s, %s)
        on conflict (brand_id, dedupe_key) do update set dismissed_at = null
        returning id, status, xmax = 0
        """,
        (brand_id, module, source, kind, title, target_url, page_id, prompt_id, passage_id,
         priority, Jsonb(why), key),
    ).fetchone()  # fmt: skip
    assert row is not None  # noqa: S101
    task_id, status, created = row
    if created or status == "open":
        if status == "open":
            connection.execute("update tasks set status = 'in_progress' where id = %s", (task_id,))
        connection.execute(
            "insert into task_events (brand_id, task_id, from_status, to_status, actor) "
            "values (%s, %s, %s, 'in_progress', 'user')",
            (brand_id, task_id, None if created else "open"),
        )
        status = "in_progress"
    return task_id, status


def _uuid(text: str) -> UUID:
    try:
        return UUID(text)
    except ValueError:
        raise problem(404, "not_found", "We can't find this item.") from None


@router.post(
    "/improve/route", operation_id="routeToImprove", responses=responses(401, 402, 403, 404, 409)
)
def route(body: Route, brand: OwnBrand, user: CurrentUser, connection: Database) -> Routed:
    """Algorithm 12 for the incoming links of FR-4.1. A contradicted claim is always High; a
    lost question opens the page that covers it, or Blog Writer when no page does; a failed
    Website Scan check is a technical fix. Opening spends no credits."""
    limits(connection, user).require(FEATURE, PART)
    with user_transaction(connection, user):
        if body.source == "fix_first":
            row = connection.execute(
                "select id, module, title from tasks where id = %s and brand_id = %s",
                (_uuid(body.id), brand.id),
            ).fetchone()
            if row is None:
                raise problem(404, "task_not_found", "We can't find this task.")
            if row[1] not in ("improve_pages", "blog_writer"):
                raise problem(409, "other_module", "This task belongs to another screen.")
            task_id, status = _reopen(connection, brand.id, row[0])
            return Routed(task_id=task_id, status=status, module=row[1],
                          target=_target(row[1], task_id, row[2]))  # fmt: skip
        if body.source == "claim":
            return _route_claim(connection, brand.id, _uuid(body.id))
        if body.source == "prompt":
            return _route_prompt(connection, brand.id, _uuid(body.id))
        return _route_scan(connection, brand.id, brand.domain, body.id)


def _reopen(connection: Connection, brand_id: UUID, task_id: UUID) -> tuple[UUID, Status]:
    row = connection.execute(
        "select status from tasks where id = %s for update", (task_id,)
    ).fetchone()
    assert row is not None  # noqa: S101
    if row[0] != "open":
        return task_id, row[0]
    connection.execute("update tasks set status = 'in_progress' where id = %s", (task_id,))
    connection.execute(
        "insert into task_events (brand_id, task_id, from_status, to_status, actor) "
        "values (%s, %s, 'open', 'in_progress', 'user')",
        (brand_id, task_id),
    )
    return task_id, "in_progress"


def _route_claim(connection: Connection, brand_id: UUID, claim_id: UUID) -> Routed:
    row = connection.execute(
        """
        select c.claim_text, c.verdict, c.evidence_quote, s.id, p.id, p.url
        from claims c left join passages s on s.id = c.evidence_passage_id
        left join pages p on p.id = s.page_id
        where c.id = %s and c.brand_id = %s
        """,
        (claim_id, brand_id),
    ).fetchone()
    if row is None:
        raise problem(404, "claim_not_found", "We can't find this claim.")
    text, verdict, quote_, passage_id, page_id, url = row
    if verdict != "contradicted":
        raise problem(409, "not_contradicted", "Only a contradicted claim needs a fix.")
    why = [f"An AI answer said: “{text}”."]
    if quote_:
        why.append(f"Your page says: “{quote_}”.")
    key = "claim:" + hashlib.sha256(fold(text).encode()).hexdigest()[:32]
    task_id, status = _start(
        connection, brand_id, module="improve_pages", source="claim", kind="claim",
        title=f"Correct what AI answers say: {text}"[:300], key=key, why=why, priority="high",
        page_id=page_id, target_url=url, passage_id=passage_id,
    )  # fmt: skip
    return Routed(task_id=task_id, status=status, module="improve_pages",
                  target=_target("improve_pages", task_id, text))  # fmt: skip


def _route_prompt(connection: Connection, brand_id: UUID, prompt_id: UUID) -> Routed:
    row = connection.execute(
        """
        select q.text, c.similarity, c.page_id, c.passage_id, c.lost, p.url, p.title
        from prompts q left join prompt_coverage c on c.prompt_id = q.id and c.brand_id = q.brand_id
        left join pages p on p.id = c.page_id
        where q.id = %s and q.brand_id = %s
        """,
        (prompt_id, brand_id),
    ).fetchone()
    if row is None:
        raise problem(404, "question_not_found", "We can't find this question.")
    text, similarity, page_id, passage_id, lost, url, title = row
    if similarity is None:
        raise problem(
            409, "not_diagnosed", "Your pages have not been compared with this question yet."
        )
    why = [f"Question: “{text}”."]
    if lost:
        why.append("The latest AI answers for it did not name you.")
    if page_id is not None and similarity >= COVERS:
        why.append(f"Your page that answers it best: {url}.")
        task_id, status = _start(
            connection, brand_id, module="improve_pages", source="prompt", kind="rewrite",
            title=f"Rewrite {title or url}", key=f"page:{page_id}", why=why, priority="medium",
            page_id=page_id, target_url=url, prompt_id=prompt_id, passage_id=passage_id,
        )  # fmt: skip
        return Routed(task_id=task_id, status=status, module="improve_pages",
                      target=_target("improve_pages", task_id, text))  # fmt: skip
    why.append("No page on your site answers this question.")
    task_id, status = _start(
        connection, brand_id, module="blog_writer", source="prompt", kind="content_gap",
        title=f"Cover a new topic: {text}", key=f"prompt:{prompt_id}", why=why,
        priority="medium", prompt_id=prompt_id,
    )  # fmt: skip
    return Routed(task_id=task_id, status=status, module="blog_writer",
                  target=_target("blog_writer", task_id, text))  # fmt: skip


def _route_scan(connection: Connection, brand_id: UUID, domain: str, check_id: str) -> Routed:
    row = connection.execute(
        "select checks from readiness_reports where brand_id = %s "
        "order by computed_at desc limit 1",
        (brand_id,),
    ).fetchone()
    check = next(
        (c for c in (row[0] if row else []) if c.get("id") == check_id), None
    )  # fmt: skip
    if check is None:
        raise problem(404, "check_not_found", "We can't find this Website Scan check.")
    if check["points"] >= check["max_points"]:
        raise problem(409, "check_passed", "This check passed, so there is nothing to fix.")
    task_id, status = _start(
        connection, brand_id, module="improve_pages", source="scan", kind="technical",
        title=f"Website Scan: {check['label']}", key=f"scan:{check_id}",
        why=[check["detail"]], priority="medium", target_url=f"https://{domain}/",
    )  # fmt: skip
    return Routed(task_id=task_id, status=status, module="improve_pages",
                  target=_target("improve_pages", task_id, check["label"]))  # fmt: skip
