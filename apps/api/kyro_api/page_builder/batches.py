"""Page Builder API: templates, the data step and the estimate (FR-6.2 to FR-6.5, BR-8, BR-41,
BR-46, API-15, FT-20, FT-41, FT-69, D-101).

Everything here is free: no credit is reserved until the owner confirms the estimate. Each step
checks the `page_builder` feature on the server (Pro and above), so Free and Starter get 402.
"""

from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

import psycopg
from fastapi import APIRouter, Response
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, Field

from kyro_api import jobs
from kyro_api.auth import CurrentUser
from kyro_api.brands import Input, OwnBrand, Queue, limits
from kyro_api.db import Database, user_transaction
from kyro_api.entitlements import Entitlements
from kyro_api.errors import problem, responses
from kyro_api.page_builder import quality
from kyro_api.page_builder import rows as data
from kyro_api.page_builder import template as templates
from kyro_api.page_builder.patterns import Prompt, detect
from kyro_api.page_builder.routes import _prompts, load_patterns

router = APIRouter(prefix="/api/brands/{brand_id}/page-builder", tags=["page-builder"])
Connection = psycopg.Connection[Any]
PAGE = "page_builder_page"


class Template(BaseModel):
    id: UUID
    task_id: UUID
    pattern: str
    variables: list[str]
    location: bool
    body: templates.Body
    slug_pattern: str
    hub_path: str
    columns: list[str]  # The CSV template's header row.
    status: Literal["open", "in_progress", "done", "verified"]
    detected_pages: int
    updated_at: datetime
    latest_batch_id: UUID | None  # The screen returns to the newest batch.


class NewTemplate(Input):
    pattern_key: str = Field(min_length=10, max_length=320)


class TemplateEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")

    body: templates.Body
    slug_pattern: str = Field(min_length=3, max_length=200)
    hub_path: str = Field(default="/", pattern=r"^/[A-Za-z0-9/_-]{0,200}$")


class TableRow(Input):
    values: dict[str, Annotated[str, Field(max_length=200)]] = Field(max_length=2)
    facts: str = Field(default="", max_length=4_000)  # Separated by semicolons.
    serves_place: bool = False
    address: str = Field(default="", max_length=300)
    phone: str = Field(default="", max_length=40)


class NewBatch(BaseModel):
    """A CSV, or the small in-app table (FR-6.3)."""

    model_config = ConfigDict(extra="forbid")

    csv: str | None = Field(default=None, max_length=data.MAX_CSV_BYTES)
    rows: list[TableRow] | None = Field(default=None, max_length=data.MAX_ROWS)


class BatchRow(BaseModel):
    position: int
    values: dict[str, str]
    facts: list[str]
    serves_place: bool | None
    validation: Literal["ok", "rejected", "duplicate"]
    reason: str | None


class Estimate(BaseModel):
    """FR-6.5: shown before the owner confirms. Nothing is reserved yet."""

    pages: int
    credits_per_page: int
    credits: int
    batch_limit: int | None
    within_limit: bool
    credits_left: int


class PageChecks(BaseModel):
    """Algorithm 13 for one page, and the address check of FR-6.8."""

    similarity: float
    most_similar: int | None  # Index into `pages`.
    unique_share: float
    facts: int
    flags: list[Literal["similar", "low_unique_share", "few_facts"]]
    slug_problem: Literal["collision", "exists"] | None


class BatchPage(BaseModel):
    id: UUID
    position: int  # The row it comes from.
    slug: str
    title: str
    flagged: bool
    checks: PageChecks
    generated: bool


class Batch(BaseModel):
    id: UUID
    template_id: UUID
    status: Literal["draft", "checking", "checked", "generating", "generated", "failed"]
    rows: list[BatchRow]
    pages: list[BatchPage]  # After the free check.
    warning: str | None  # When a page is flagged: many thin pages can harm the whole site.
    thresholds: dict[str, float | int | str] | None  # The values the checks used.
    estimate: Estimate
    created_at: datetime


_TEMPLATE = """
select p.id, p.task_id, p.pattern, p.variables, p.location, p.body, p.slug_pattern, p.hub_path,
  t.status, p.detected_pages, p.updated_at,
  (select b.id from pb_batches b where b.template_id = p.id
   order by b.created_at desc limit 1) as latest_batch_id
from pb_templates p join tasks t on t.id = p.task_id
where p.brand_id = %s and p.id = %s
"""


def get_template(connection: Connection, brand_id: UUID, template_id: UUID) -> Template:
    with connection.cursor(row_factory=dict_row) as cursor:
        row = cursor.execute(_TEMPLATE, (brand_id, template_id)).fetchone()
    if row is None:
        raise problem(404, "template_not_found", "We can't find this template.")
    columns = data.columns(row["variables"], row["location"])
    return Template.model_validate(row | {"columns": columns})


@router.post(
    "/templates",
    status_code=201,
    operation_id="createPageTemplate",
    responses=responses(400, 401, 402, 403, 404),
)
def create_template(
    body: NewTemplate, brand: OwnBrand, user: CurrentUser, connection: Database
) -> Template:
    """FR-6.2: "Create template" on a pattern. The pattern becomes a shared task (BR-34). Asking
    again returns the same template."""
    limits(connection, user).require("page_builder")
    with user_transaction(connection, user):
        rows = {r.key: r for r in load_patterns(connection, brand.id)}
        prompts: list[Prompt] = _prompts(connection, brand.id)
    found = rows.get(body.pattern_key)
    pattern = next((p for p in detect(prompts) if p.key == body.pattern_key), None)
    if found is None or pattern is None:
        raise problem(404, "pattern_not_found", "This pattern is no longer in your questions.")
    if found.template_id:
        return get_template(connection, brand.id, found.template_id)
    draft, slug = templates.draft(pattern)
    with connection.transaction():
        task = connection.execute(
            "insert into tasks (brand_id, module, source, title, priority, status, why, "
            "dedupe_key) values (%s, 'page_builder', 'prompt', %s, %s, 'in_progress', %s, %s) "
            "on conflict (brand_id, dedupe_key) do nothing returning id",
            (brand.id, pattern.name, found.priority, Jsonb(found.why), pattern.key),
        ).fetchone()
        if task is None:  # A task from before, such as a dismissed one: use it again.
            task = connection.execute(
                "update tasks set dismissed_at = null where brand_id = %s and dedupe_key = %s "
                "returning id",
                (brand.id, pattern.key),
            ).fetchone()
        else:
            connection.execute(
                "insert into task_events (brand_id, task_id, from_status, to_status, actor) "
                "values (%s, %s, 'open', 'in_progress', 'user')",
                (brand.id, task[0]),
            )
        assert task is not None  # noqa: S101
        row = connection.execute(
            "insert into pb_templates (brand_id, task_id, pattern, variables, location, "
            "prompt_ids, body, slug_pattern) values (%s, %s, %s, %s, %s, %s, %s, %s) "
            "on conflict (task_id) do update set task_id = excluded.task_id returning id",
            (brand.id, task[0], pattern.name, pattern.variables, pattern.location,
             [p.id for p in pattern.prompts], Jsonb(draft.model_dump()), slug),
        ).fetchone()  # fmt: skip
    assert row is not None  # noqa: S101
    return get_template(connection, brand.id, row[0])


@router.get(
    "/templates/{template_id}", operation_id="getPageTemplate", responses=responses(401, 403, 404)
)
def read_template(
    template_id: UUID, brand: OwnBrand, user: CurrentUser, connection: Database
) -> Template:
    with user_transaction(connection, user):
        return get_template(connection, brand.id, template_id)


@router.put(
    "/templates/{template_id}",
    operation_id="updatePageTemplate",
    responses=responses(400, 401, 402, 403, 404),
)
def update_template(
    template_id: UUID, body: TemplateEdit, brand: OwnBrand, user: CurrentUser, connection: Database
) -> Template:
    """The owner edits the fixed text. A template that loses a variable is refused (FR-6.2)."""
    limits(connection, user).require("page_builder")
    found = get_template(connection, brand.id, template_id)
    try:
        templates.check(body.body, body.slug_pattern, found.variables)
    except templates.TemplateError as error:
        raise problem(400, error.code, error.message) from None
    connection.execute(
        "update pb_templates set body = %s, slug_pattern = %s, hub_path = %s "
        "where brand_id = %s and id = %s",
        (Jsonb(body.body.model_dump()), body.slug_pattern, body.hub_path, brand.id, template_id),
    )
    return get_template(connection, brand.id, template_id)


@router.get(
    "/templates/{template_id}/csv",
    operation_id="getPageTemplateCsv",
    responses=responses(401, 403, 404),
    response_class=Response,
)
def template_csv(
    template_id: UUID, brand: OwnBrand, user: CurrentUser, connection: Database
) -> Response:
    """FR-6.3: the downloadable CSV template, built from the variables: a header row only, so
    no example value can pass for real data."""
    with user_transaction(connection, user):
        found = get_template(connection, brand.id, template_id)
    return Response(
        ",".join(found.columns) + "\r\n",
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="page-builder.csv"'},
    )


def _rows(body: NewBatch, found: Template) -> list[data.Row]:
    if (body.csv is None) == (body.rows is None):
        raise problem(400, "rows_or_csv", "Send a CSV or the table, not both.")
    if body.csv is not None:
        try:
            return data.parse_csv(body.csv, found.variables, found.location)
        except data.RowsError as error:
            raise problem(400, error.code, error.message) from None
    rows = [
        data.Row(
            values={v: " ".join(row.values.get(v, "").split()) for v in found.variables},
            facts=data.facts_of(row.facts),
            serves_place=row.serves_place if found.location else None,
            extra={k: v for k, v in (("address", row.address), ("phone", row.phone)) if v},
        )
        for row in body.rows or []
    ]
    if not rows:
        raise problem(400, "no_rows", "Add at least one row.")
    return rows


def estimate(connection: Connection, rights: Entitlements, pages: int) -> Estimate:
    row = connection.execute(
        "select (select credits from credit_costs where action = %s), "
        "private.available_credits(%s)",
        (PAGE, rights.user_id),
    ).fetchone()
    assert row is not None  # noqa: S101
    limit = rights.limit("page_builder_batch")
    return Estimate(
        pages=pages, credits_per_page=row[0], credits=pages * row[0], batch_limit=limit,
        within_limit=limit is None or pages <= limit, credits_left=row[1],
    )  # fmt: skip


def get_batch(
    connection: Connection, rights: Entitlements, brand_id: UUID, batch_id: UUID
) -> Batch:
    with connection.cursor(row_factory=dict_row) as cursor:
        batch = cursor.execute(
            "select id, template_id, status, thresholds, created_at from pb_batches "
            "where brand_id = %s and id = %s",
            (brand_id, batch_id),
        ).fetchone()
        if batch is None:
            raise problem(404, "batch_not_found", "We can't find this batch.")
        rows = cursor.execute(
            "select position, data, facts, serves_place, validation, reason from pb_rows "
            "where batch_id = %s order by position",
            (batch_id,),
        ).fetchall()
    found = [
        BatchRow(position=r["position"], values=r["data"]["values"], facts=r["facts"],
                 serves_place=r["serves_place"], validation=r["validation"], reason=r["reason"])
        for r in rows
    ]  # fmt: skip
    with connection.cursor(row_factory=dict_row) as cursor:
        pages = cursor.execute(
            "select g.id, r.position, g.slug, g.title, g.flagged, g.checks, "
            "g.generated_at is not null as generated from pb_pages g "
            "join pb_rows r on r.id = g.row_id where g.batch_id = %s order by r.position",
            (batch_id,),
        ).fetchall()
    ok = sum(r.validation == "ok" for r in found)
    cost = estimate(connection, rights, ok)
    warning = quality.WARNING if any(p["flagged"] for p in pages) else None
    return Batch.model_validate(
        batch | {"rows": found, "pages": pages, "warning": warning, "estimate": cost}
    )


def queue_check(connection: Connection, queue: Queue, brand_id: UUID, batch_id: UUID) -> None:
    moved = connection.execute(
        "update pb_batches set status = 'checking' where brand_id = %s and id = %s "
        "and status in ('draft', 'checking') returning id",
        (brand_id, batch_id),
    ).fetchone()
    if moved is None:
        return  # Already checked: nothing to do.
    try:
        queue(jobs.CHECK_PAGE_BATCH, str(batch_id))
    except jobs.QueueUnavailableError:
        connection.execute("update pb_batches set status = 'draft' where id = %s", (batch_id,))
        raise problem(503, "queue_unavailable", "Try the check again in a minute.") from None


@router.post(
    "/templates/{template_id}/batches",
    status_code=201,
    operation_id="createPageBatch",
    responses=responses(400, 401, 402, 403, 404),
)
def create_batch(
    template_id: UUID,
    body: NewBatch,
    brand: OwnBrand,
    user: CurrentUser,
    connection: Database,
    queue: Queue,
) -> Batch:
    """FR-6.3, FT-69: every row is validated now, before any credit is used."""
    rights = limits(connection, user)
    rights.require("page_builder")
    found = get_template(connection, brand.id, template_id)
    rows = data.validate(_rows(body, found), found.variables, found.location)
    with connection.transaction():
        batch = connection.execute(
            "insert into pb_batches (brand_id, template_id) values (%s, %s) returning id",
            (brand.id, template_id),
        ).fetchone()
        assert batch is not None  # noqa: S101
        for position, row in enumerate(rows, start=1):
            connection.execute(
                "insert into pb_rows (brand_id, batch_id, position, data, facts, serves_place, "
                "validation, reason) values (%s, %s, %s, %s, %s, %s, %s, %s)",
                (brand.id, batch[0], position, Jsonb({"values": row.values, **row.extra}),
                 row.facts, row.serves_place, row.validation, row.reason),
            )  # fmt: skip
    if any(row.validation == "ok" for row in rows):
        queue_check(connection, queue, brand.id, batch[0])
    return get_batch(connection, rights, brand.id, batch[0])


@router.post(
    "/batches/{batch_id}/check",
    operation_id="checkPageBatch",
    responses=responses(401, 402, 403, 404, 503),
)
def check_batch(
    batch_id: UUID, brand: OwnBrand, user: CurrentUser, connection: Database, queue: Queue
) -> Batch:
    """Queues the free check again, for a batch whose check could not be queued."""
    rights = limits(connection, user)
    rights.require("page_builder")
    get_batch(connection, rights, brand.id, batch_id)
    queue_check(connection, queue, brand.id, batch_id)
    return get_batch(connection, rights, brand.id, batch_id)


@router.get("/batches/{batch_id}", operation_id="getPageBatch", responses=responses(401, 403, 404))
def read_batch(batch_id: UUID, brand: OwnBrand, user: CurrentUser, connection: Database) -> Batch:
    return get_batch(connection, limits(connection, user), brand.id, batch_id)
