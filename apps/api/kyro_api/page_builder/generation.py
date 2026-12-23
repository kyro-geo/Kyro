"""Writing a batch: reserve, write, check, save and charge (FR-6.3, FR-6.4, FR-6.7, BR-7, BR-8,
BR-12, BR-25, BR-41, BR-46, UC-12, API-15, FT-20, FT-41, FT-103, D-101).

Money follows Blog Writer (`kyro_api.blog.generation`) and `kyro_api.credits`:

- The owner confirms the estimate. The API checks the plan's batch size, then reserves the price
  of every page still to write, from `credit_costs`, before it queues the job. A retry with the
  same idempotency key returns the same job and never reserves twice.
- The worker writes the pages in calls of up to five, runs every passage through the fact guard
  against that page's own facts, checks the pages again (Algorithm 13), and saves the delivered
  pages and the charge in one transaction. A page is delivered when its opening survives the
  guard. Only delivered pages are charged; the rest of the reservation is released.
- Nothing delivered, a provider failure on every call, the spend cap or any error releases the
  credits and saves nothing.

Kyro never publishes the pages (BR-19): the owner downloads them.
"""

import uuid
from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

import psycopg
import structlog
from fastapi import APIRouter, Depends, HTTPException
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from kyro_api import credits, jobs
from kyro_api.auth import CurrentUser
from kyro_api.blog.review import Passage, _Guard
from kyro_api.brands import OwnBrand, Queue, limits
from kyro_api.crawler.embed import Embedder
from kyro_api.db import Database
from kyro_api.entitlements import Entitlements, load
from kyro_api.errors import problem, responses
from kyro_api.improve.generation import _finish, _release_if_held, not_queued
from kyro_api.improve.pack import Evidence
from kyro_api.improve.writer import Writer
from kyro_api.measure.provider import ProviderError, Usage
from kyro_api.measure.spend import Payer, SpendCapReachedError, SpendGuard
from kyro_api.page_builder import quality
from kyro_api.page_builder import template as templates
from kyro_api.page_builder.checks import thresholds
from kyro_api.page_builder.writing import (
    CHUNK,
    PageBrief,
    PagesProposal,
    highest_cost,
    write_pages,
)
from kyro_api.settings import Settings, get_settings

log = structlog.stdlib.get_logger(__name__)
Connection = psycopg.Connection[Any]
PAGE = "page_builder_page"
NOT_DELIVERED = "pages_not_delivered"  # Every page failed the fact guard.
READY = ("checked", "generated", "failed")  # A batch that may be (re)written.


def _key(batch_id: UUID, request_key: str) -> str:
    return f"pages:{batch_id}:{request_key}"


def _hold(quantity: int) -> Any:
    return credits.HOLD + credits.HOLD_PER_UNIT * quantity


def start(
    connection: Connection, rights: Entitlements, *, brand_id: UUID, batch_id: UUID, key: str
) -> UUID:
    """Reserves the credits and records the job; the caller queues it. 402 without the feature,
    above the batch size or without the credits; 404 for an unknown batch; 409 when the batch is
    not checked yet, has nothing left to write, or is being written."""
    rights.require("page_builder")
    batch = connection.execute(
        "select b.status, p.task_id from pb_batches b join pb_templates p on p.id = b.template_id "
        "where b.brand_id = %s and b.id = %s",
        (brand_id, batch_id),
    ).fetchone()
    if batch is None:
        raise problem(404, "batch_not_found", "We can't find this batch.")
    retried = _job_for_key(connection, brand_id, batch_id, key)
    if retried:
        return retried
    status, task_id = batch
    if status == "generating" and release_stuck(connection, batch_id):
        status = "failed"  # Its job ended without settling the batch (a worker crash).
    if status == "generating":
        raise problem(409, "generation_in_progress", "Kyro is already writing these pages.")
    if status not in READY:
        raise problem(409, "batch_not_checked", "Wait for the checks to finish first.")
    left = connection.execute(
        "select count(*) from pb_pages where batch_id = %s and generated_at is null", (batch_id,)
    ).fetchone()
    pages = int(left[0]) if left else 0
    if pages == 0:
        raise problem(409, "nothing_to_write", "Every page of this batch is already written.")
    # BR-8: the plan's batch size, before anything is reserved.
    rights.require_room("page_builder_batch", 0, pages, code="batch_too_large")
    reservation = credits.reserve(
        connection, rights, brand_id=brand_id, action=PAGE, quantity=pages,
        key=_key(batch_id, key), hold=_hold(pages),
    )  # fmt: skip
    try:
        with connection.transaction():
            moved = connection.execute(
                "update pb_batches set status = 'generating', error_code = null "
                "where id = %s and status = any(%s) returning id",
                (batch_id, list(READY)),
            ).fetchone()
            if moved is None:
                raise problem(409, "generation_in_progress", "Kyro is already writing these pages.")
            row = connection.execute(
                "insert into opt_jobs (brand_id, task_id, type, reservation_id, brief) "
                "values (%s, %s, %s, %s, %s) returning id",
                (brand_id, task_id, PAGE, reservation.id,
                 Jsonb({"batch_id": str(batch_id), "pages": pages})),
            ).fetchone()  # fmt: skip
            assert row is not None  # noqa: S101
            connection.execute(
                "update pb_batches set job_id = %s where id = %s", (row[0], batch_id)
            )
    except psycopg.errors.UniqueViolation:  # The pattern's other batch is being written.
        mine = _job_for_reservation(connection, reservation.id)
        if mine:
            return mine
        _release_if_held(connection, reservation.id, "generation_in_progress")
        raise problem(
            409, "generation_in_progress", "Kyro is already writing pages for this pattern."
        ) from None
    except HTTPException:
        # Two requests with one key share one reservation: the one that lost the race must not
        # release the credits the winner's job is about to spend. It returns that job instead.
        mine = _job_for_reservation(connection, reservation.id)
        if mine:
            return mine
        _release_if_held(connection, reservation.id, "generation_in_progress")
        raise
    return UUID(str(row[0]))


def _job_for_key(connection: Connection, brand_id: UUID, batch_id: UUID, key: str) -> UUID | None:
    row = connection.execute(
        "select j.id from opt_jobs j join credit_reservations r on r.id = j.reservation_id "
        "where j.brand_id = %s and r.idempotency_key = %s and j.type = %s",
        (brand_id, _key(batch_id, key), PAGE),
    ).fetchone()
    return UUID(str(row[0])) if row else None


def _job_for_reservation(connection: Connection, reservation_id: UUID) -> UUID | None:
    row = connection.execute(
        "select id from opt_jobs where reservation_id = %s and type = %s", (reservation_id, PAGE)
    ).fetchone()
    return UUID(str(row[0])) if row else None


def release_stuck(connection: Connection, batch_id: UUID | None = None) -> int:
    """Batches left 'generating' by a job that ended without settling them: a worker that died
    (its job is then failed as abandoned) or one that had no key. Written when any page is,
    else failed. Safe to run often; with a batch id, only that batch."""
    return connection.execute(
        "update pb_batches b set status = case when exists (select 1 from pb_pages g "
        "where g.batch_id = b.id and g.generated_at is not null) then 'generated' "
        "else 'failed' end, error_code = j.error_code from opt_jobs j "
        "where j.id = b.job_id and b.status = 'generating' "
        "and j.status in ('succeeded', 'failed') and (%s::uuid is null or b.id = %s)",
        (batch_id, batch_id),
    ).rowcount


class Written(BaseModel):
    page_id: UUID
    opening: str
    description: str
    faq: list[dict[str, str]]
    passages: list[dict[str, Any]]
    checks: dict[str, Any]
    flagged: bool


def _names(connection: Connection, brand_id: UUID) -> list[str]:
    row = connection.execute(
        "select coalesce(name, ''), aliases, coalesce(city, ''), coalesce(category, '') "
        "from brands where id = %s",
        (brand_id,),
    ).fetchone()
    return [n for n in ([row[0], *row[1], row[2], row[3]] if row else []) if n]


def _review(
    draft: Any, facts: list[str], names: list[str], question: str
) -> tuple[Passage, Passage, Passage]:
    """Only this page's facts are evidence: a fact of another row is unsupported here."""
    guard = _Guard([Evidence(uuid.uuid4(), "user", f, None) for f in facts], names, strict=True)
    opening = guard("summary", "Opening", draft.opening)
    description = guard("seo", "meta_description", draft.meta_description)
    if draft.faq_answer and question:
        answer = guard("faq_answer", question, draft.faq_answer)
    else:
        answer = Passage("faq_answer", question, "", "rejected", ["No answer from your facts."], [])
    return opening, description, answer


def _load_pages(
    connection: Connection, batch_id: UUID
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    with connection.cursor(row_factory=dict_row) as cursor:
        batch = cursor.execute(
            "select b.brand_id, p.body, p.variables, coalesce(nullif(r.name, ''), r.domain) "
            "as brand from pb_batches b join pb_templates p on p.id = b.template_id "
            "join brands r on r.id = b.brand_id where b.id = %s",
            (batch_id,),
        ).fetchone()
        pages = cursor.execute(
            "select g.id, g.generated_at, w.data, w.facts, g.opening, g.faq from pb_pages g "
            "join pb_rows w on w.id = g.row_id where g.batch_id = %s order by w.position",
            (batch_id,),
        ).fetchall()
    assert batch is not None  # noqa: S101 - the job's batch cascades with it
    return batch, pages


def run(
    connection: Connection,
    job_id: UUID,
    *,
    writer: Writer,
    guard: SpendGuard,
    embed: Embedder,
    settings: Settings,
) -> str:
    """The worker's part. Safe to run twice: a settled job is left alone, and a job another
    worker holds is skipped. Returns the job's status."""
    with connection.cursor(row_factory=dict_row) as cursor:
        job = cursor.execute(
            "select j.id, j.brand_id, j.status, j.reservation_id, j.brief, r.user_id, "
            "r.quantity, r.idempotency_key as key from opt_jobs j "
            "join credit_reservations r on r.id = j.reservation_id where j.id = %s and j.type = %s",
            (job_id, PAGE),
            prepare=False,
        ).fetchone()
    if job is None:
        return "missing"
    if job["status"] in ("succeeded", "failed"):
        return str(job["status"])
    started = connection.execute(
        "update opt_jobs set status = 'running' where id = %s and status in ('queued', 'running') "
        "returning id",
        (job_id,),
    ).fetchone()
    if started is None:
        return "settled"
    batch_id = UUID(job["brief"]["batch_id"])

    def generate() -> list[Written]:
        batch, pages = _load_pages(connection, batch_id)
        body = templates.Body.model_validate(batch["body"])
        todo = [p for p in pages if p["generated_at"] is None][: job["quantity"]]
        names = _names(connection, batch["brand_id"])
        drafts: dict[UUID, Any] = {}
        failure: Exception | None = None
        for start_at in range(0, len(todo), CHUNK):
            chunk = todo[start_at : start_at + CHUNK]
            briefs: list[PageBrief] = []
            for page in chunk:
                values = dict(page["data"]["values"]) | {templates.BRAND: batch["brand"]}
                question = templates.fill(body.faq_question, values, html=False) if body.faq else ""
                briefs.append(PageBrief(templates.fill(body.title, values, html=False), question,
                                        list(page["facts"])))  # fmt: skip

            def call(b: list[PageBrief] = briefs) -> tuple[PagesProposal, Usage]:
                return write_pages(writer, batch["brand"], b)

            try:
                proposal, _ = guard.paid(
                    call,
                    usage_of=lambda reply: reply[1],
                    payer=Payer(job["user_id"], batch["brand_id"]),
                    purpose=PAGE,
                    provider=writer.provider,
                    model=writer.model,
                    highest_cost=highest_cost(writer),
                )
            except SpendCapReachedError as capped:
                failure = capped
                break  # Nothing more may be paid for today.
            except ProviderError as error:
                failure = error
                continue  # This call is lost; the other pages may still be written.
            by_number = {d.number: d for d in proposal.pages}
            for number, (page, brief) in enumerate(zip(chunk, briefs, strict=True), start=1):
                if number in by_number:
                    drafts[page["id"]] = (by_number[number], brief)
        if not drafts and failure is not None:
            raise failure
        written = []
        for page in todo:
            if page["id"] not in drafts:
                continue
            draft, brief = drafts[page["id"]]
            # The page's own title and question, and its values, are the owner's words.
            shown = [str(v) for v in page["data"]["values"].values()]
            shown += [brief.title, brief.faq_question]
            opening, description, answer = _review(draft, brief.facts, [*names, *shown],
                                                   brief.faq_question)  # fmt: skip
            if not opening.kept:
                continue
            faq = [{"question": brief.faq_question, "answer": answer.text}] if answer.kept else []
            written.append(Written(
                page_id=page["id"], opening=opening.text,
                description=description.text if description.kept else "",
                faq=faq,
                passages=[p.stored() for p in (opening, description, answer)],
                checks={}, flagged=False,
            ))  # fmt: skip
        _recheck(written, pages, body, batch, embed, settings)
        return written

    def save(transaction: Connection, written: list[Written]) -> int:
        saved = 0  # Only rows this job really wrote are charged.
        for page in written:
            saved += transaction.execute(
                "update pb_pages set opening = %s, description = %s, faq = %s, passages = %s, "
                "checks = %s, flagged = %s, generated_at = now() "
                "where id = %s and generated_at is null",
                (page.opening, page.description[:500], Jsonb(page.faq), Jsonb(page.passages),
                 Jsonb(page.checks), page.flagged, page.page_id),
            ).rowcount  # fmt: skip
        if saved:
            _settle(transaction, job_id, batch_id, None)
        return saved

    error: str | None = None
    try:
        rights = load(connection, job["user_id"])
        delivered = credits.run_metered(
            connection, rights, brand_id=job["brand_id"], action=PAGE, quantity=job["quantity"],
            key=job["key"], generate=generate, save=save,
        )  # fmt: skip
        log.info("pages_written", job_id=str(job_id), credits=delivered.reservation.charged_credits)
        return "succeeded"
    except credits.GenerationInProgressError:
        return "running"
    except credits.ReservationSettledError as settled:
        error = None if settled.reservation.state == "charged" else "not_delivered"
    except credits.NothingDeliveredError:
        error = NOT_DELIVERED
    except SpendCapReachedError:
        error = "spend_cap_reached"
    except ProviderError as failure:
        error = failure.code
    except HTTPException as refused:
        _release_if_held(connection, job["reservation_id"], "plan_changed")
        error = str(refused.detail.get("code") if isinstance(refused.detail, dict) else "refused")
    except Exception:
        _release_if_held(connection, job["reservation_id"], "unexpected_error")
        _settle(connection, job_id, batch_id, "unexpected_error")
        raise
    _settle(connection, job_id, batch_id, error)
    log.info("pages_finished", job_id=str(job_id), error=error)
    return "failed" if error else "succeeded"


def _recheck(
    written: list[Written],
    pages: list[dict[str, Any]],
    body: templates.Body,
    batch: dict[str, Any],
    embed: Embedder,
    settings: Settings,
) -> None:
    """Algorithm 13 again, with the written text: every page of the batch, so a new page is
    compared with the ones written before."""
    by_id = {w.page_id: w for w in written}
    inputs = []
    for page in pages:
        mine = by_id.get(page["id"])
        opening = mine.opening if mine else page["opening"]
        faq = mine.faq if mine else page["faq"]
        inputs.append(quality.PageInput(dict(page["data"]["values"]), list(page["facts"]),
                                        opening, faq[0]["answer"] if faq else ""))  # fmt: skip
    texts = [quality.page_text(body, batch["brand"], p) for p in inputs]
    compare = ([quality.variable_text(p) for p in inputs]
               if settings.page_builder_similarity_on == "variable" else None)  # fmt: skip
    fixed = quality.fixed_words(body, batch["brand"], batch["variables"])
    results = quality.check(texts, [len(p.facts) for p in inputs], fixed, embed,
                            thresholds(settings), compare)  # fmt: skip
    for page, result in zip(pages, results, strict=True):
        if page["id"] in by_id:
            target = by_id[page["id"]]
            target.checks = result.stored() | {"slug_problem": None}
            target.flagged = result.flagged


def _settle(connection: Connection, job_id: UUID, batch_id: UUID, error: str | None) -> None:
    """The job's end, and the batch's: written when any page is, else failed."""
    _finish(connection, job_id, error)
    connection.execute(
        "update pb_batches b set status = case when exists (select 1 from pb_pages g "
        "where g.batch_id = b.id and g.generated_at is not null) then 'generated' "
        "else 'failed' end, error_code = %s where b.id = %s and b.status = 'generating'",
        (error, batch_id),
    )


# The API -------------------------------------------------------------------------------------

router = APIRouter(prefix="/api/brands/{brand_id}/page-builder", tags=["page-builder"])


class Generate(BaseModel):
    idempotency_key: str = Field(min_length=8, max_length=100, pattern=r"^[A-Za-z0-9_-]+$")


class PagesJob(BaseModel):
    id: UUID
    batch_id: UUID
    status: Literal["queued", "running", "succeeded", "failed"]
    error_code: str | None
    credit_state: Literal["reserved", "charged", "released", "refunded"] | None
    credits: int | None  # Reserved, then what was charged.
    pages: int  # Pages reserved for.
    created_at: datetime
    finished_at: datetime | None


def job_state(connection: Connection, brand_id: UUID, job_id: UUID) -> PagesJob:
    with connection.cursor(row_factory=dict_row) as cursor:
        found = cursor.execute(
            "select j.id, (j.brief ->> 'batch_id')::uuid as batch_id, j.status, j.error_code, "
            "j.created_at, j.finished_at, r.state as credit_state, "
            "coalesce(r.charged_credits, r.credits) as credits, r.quantity as pages "
            "from opt_jobs j join credit_reservations r on r.id = j.reservation_id "
            "where j.brand_id = %s and j.id = %s and j.type = %s",
            (brand_id, job_id, PAGE),
        ).fetchone()
    if found is None:
        raise problem(404, "job_not_found", "We can't find this job.")
    return PagesJob.model_validate(found)


@router.post(
    "/batches/{batch_id}/generate",
    status_code=202,
    operation_id="generatePages",
    responses=responses(400, 401, 402, 403, 404, 409, 503),
)
def generate_pages(
    batch_id: UUID,
    body: Generate,
    brand: OwnBrand,
    user: CurrentUser,
    connection: Database,
    queue: Queue,
    settings: Annotated[Settings, Depends(get_settings)],
) -> PagesJob:
    """API-15, after the owner confirms the estimate: 2 credits a page from the credit costs are
    reserved now, charged only for delivered pages, and released otherwise. The same idempotency
    key returns the same job."""
    rights = limits(connection, user)
    rights.require("page_builder")
    if not settings.anthropic_api_key.get_secret_value():
        raise problem(503, "writer_unavailable", "Writing is not switched on yet.")
    job_id = start(connection, rights, brand_id=brand.id, batch_id=batch_id,
                   key=body.idempotency_key)  # fmt: skip
    if job_state(connection, brand.id, job_id).status == "queued":
        try:
            queue(jobs.GENERATE_PAGES, str(job_id))
        except jobs.QueueUnavailableError:
            if not_queued(connection, job_id):
                _settle(connection, job_id, batch_id, "queue_unavailable")
                raise problem(503, "queue_unavailable", "Try again in a minute.") from None
    return job_state(connection, brand.id, job_id)


@router.get("/jobs/{job_id}", operation_id="getPagesJob", responses=responses(401, 403, 404))
def get_job(job_id: UUID, brand: OwnBrand, user: CurrentUser, connection: Database) -> PagesJob:
    return job_state(connection, brand.id, job_id)
