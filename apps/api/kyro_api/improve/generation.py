"""Stages 5 to 8 of Improve Pages for one task: reserve, write, check, decide (FR-4.2, FR-4.8,
FR-10.7, BR-12, BR-25, API-10, D-062).

Money follows D-017 and `kyro_api.credits`:

- The API reserves the credits of a section rewrite before queuing the job (stage 6). A retry
  with the same idempotency key returns the same job and never reserves twice.
- The worker writes, runs every edit through the fact guard, and saves the edits and the charge
  in one transaction. Nothing delivered (every edit rejected by the guard), a provider failure,
  the spend cap or any error releases the credits instead.
- When the user rejects every edit the guard let through, the charge is refunded (BR-12).

The model's text is data: it is stored and shown as plain text, never run or published.
"""

import hashlib
import re
from collections.abc import Callable
from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

import psycopg
import structlog
from fastapi import APIRouter, Depends, HTTPException
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field, field_validator

from kyro_api import credits, jobs
from kyro_api.auth import CurrentUser
from kyro_api.brands import Input, OwnBrand, Queue, limits
from kyro_api.crawler.embed import Embedder
from kyro_api.db import Database
from kyro_api.entitlements import Entitlements, load
from kyro_api.errors import problem, responses
from kyro_api.improve.factguard import GUARD_VERSION
from kyro_api.improve.pack import NoTargetError, build_pack
from kyro_api.improve.rewrite import Review, review
from kyro_api.improve.writer import Writer
from kyro_api.measure.provider import ProviderError
from kyro_api.measure.spend import Payer, SpendCapReachedError, SpendGuard
from kyro_api.settings import Settings, get_settings
from kyro_api.text import is_plain

log = structlog.stdlib.get_logger(__name__)
Connection = psycopg.Connection[Any]
ACTION = "rewrite_section"
# Tasks whose fix is a rewrite of a passage. Technical fixes are free; content gaps and topics
# belong to the Blog Writer.
REWRITABLE = ("rewrite", "structural", "claim")
Decision = Literal["accepted", "rejected"]
# Attempts on one task that the fact guard rejected whole, in a day, before Kyro stops retrying:
# each costs a model call and charges nothing (D-062).
MAX_REJECTED_ATTEMPTS = 3
# A placeholder, also when the user edited part of it: "[add verified stat", "[ ADD VERIFIED".
_PLACEHOLDER = re.compile(r"\badd\s+verified\s+(?:stat|quote)\b", re.IGNORECASE)
# Failures that paid for a model call and charged nothing.
_PAID_FAILURES = ("all_edits_rejected", "rewrite_invalid", "rewrite_cut_short",
                  "rewrite_incomplete", "rewrite_refused")  # fmt: skip


def _key(task_id: UUID, request_key: str) -> str:
    return f"rewrite:{task_id}:{request_key}"


def start(
    connection: Connection, rights: Entitlements, *, brand_id: UUID, task_id: UUID, key: str
) -> UUID:
    """Reserves the credits and records the job. The caller queues it. Raises 402 without the
    feature or the credits, 404 for an unknown task, 409 for a task that is not a rewrite."""
    task = connection.execute(
        "select module, kind, page_id from tasks where brand_id = %s and id = %s",
        (brand_id, task_id),
    ).fetchone()
    if task is None:
        raise problem(404, "task_not_found", "We can't find this task.")
    module, kind, page_id = task
    if module != "improve_pages" or kind not in REWRITABLE or page_id is None:
        raise problem(409, "not_rewritable", "This task is not fixed by rewriting a passage.")
    retried = connection.execute(
        "select j.id from opt_jobs j join credit_reservations r on r.id = j.reservation_id "
        "where j.brand_id = %s and j.task_id = %s and r.idempotency_key = %s",
        (brand_id, task_id, _key(task_id, key)),
    ).fetchone()
    if retried:  # The same request again: its job, whatever has happened since.
        return UUID(str(retried[0]))
    rejected = connection.execute(
        "select count(*) from opt_jobs where task_id = %s and error_code = any(%s) "
        "and finished_at > now() - interval '1 day'",
        (task_id, list(_PAID_FAILURES)),
    ).fetchone()
    if rejected and rejected[0] >= MAX_REJECTED_ATTEMPTS:
        raise problem(
            429, "too_many_attempts",
            "Kyro could not write a safe edit for this passage today. Add facts to your evidence "
            "list, or try again tomorrow.",
        )  # fmt: skip
    busy = connection.execute(
        "select 1 from opt_jobs where task_id = %s and status in ('queued', 'running')", (task_id,)
    ).fetchone()
    if busy:
        raise problem(409, "generation_in_progress", "Kyro is already rewriting this passage.")
    reservation = credits.reserve(
        connection, rights, brand_id=brand_id, action=ACTION, quantity=1, key=_key(task_id, key)
    )
    try:
        row = connection.execute(
            "insert into opt_jobs (brand_id, task_id, page_id, type, reservation_id) "
            "values (%s, %s, %s, %s, %s) on conflict (reservation_id) do nothing returning id",
            (brand_id, task_id, page_id, ACTION, reservation.id),
        ).fetchone()
    except psycopg.errors.UniqueViolation:  # Another request started one a moment ago.
        _release_if_held(connection, reservation.id, "generation_in_progress")
        raise problem(
            409, "generation_in_progress", "Kyro is already rewriting this passage."
        ) from None
    if row is None:
        row = connection.execute(
            "select id from opt_jobs where reservation_id = %s and brand_id = %s and task_id = %s",
            (reservation.id, brand_id, task_id),
        ).fetchone()
        if row is None:  # The key was used for another task of this account.
            raise problem(409, "key_reused", "This request was already used for something else.")
    return UUID(str(row[0]))


def not_queued(connection: Connection, job_id: UUID, reason: str = "queue_unavailable") -> bool:
    """Nothing was written (the queue was down, or the writer has no key), so nothing is held
    or charged. A job a worker already started is left to it."""
    found = connection.execute(
        "update opt_jobs set status = 'failed', error_code = %s, finished_at = now() "
        "where id = %s and status = 'queued' returning reservation_id",
        (reason, job_id),
    ).fetchone()
    if found and found[0]:
        _release_if_held(connection, found[0], reason)
    return found is not None


def fail_abandoned(connection: Connection) -> int:
    """Jobs whose worker died: their hold ran out and the credits were released, so the job can
    only have failed. Safe to run often."""
    return connection.execute(
        "update opt_jobs j set status = 'failed', error_code = 'abandoned', finished_at = now() "
        "from credit_reservations r where r.id = j.reservation_id "
        "and j.status in ('queued', 'running') and r.state = 'released'"
    ).rowcount


def _finish(connection: Connection, job_id: UUID, error: str | None) -> None:
    connection.execute(
        "update opt_jobs set status = %s, error_code = %s, finished_at = now() "
        "where id = %s and status in ('queued', 'running')",
        ("failed" if error else "succeeded", error, job_id),
    )


def _save_edits(
    connection: Connection, job: dict[str, Any], source_hash: str, found: Review
) -> None:
    for position, edit in enumerate(found.edits):
        connection.execute(
            "insert into edits (brand_id, job_id, passage_id, original, proposed, evidence_refs, "
            "verdict, reason, why, key_points, source_hash, guard_version, position, kind, "
            "question, answers) "
            "values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (
                job["brand_id"], job["id"], job["passage_id"], edit.original, edit.proposed,
                edit.evidence_refs, edit.result.verdict, edit.result.reason, edit.why,
                Jsonb({"kept": edit.result.key_points.kept,
                       "dropped": edit.result.key_points.dropped,
                       "contradicted": edit.result.key_points.contradicted,
                       "blocked": edit.result.key_points.blocked}),
                source_hash, GUARD_VERSION, position,
                "faq" if edit.question is not None else "passage", edit.question,
                edit.answers if edit.question is not None else None,
            ),
        )  # fmt: skip


def run(
    connection: Connection,
    job_id: UUID,
    *,
    writer: Writer,
    guard: SpendGuard,
    embed: Callable[[], Embedder],
) -> str:
    """The worker's part. Safe to run twice: a settled job is left alone, and a job another
    worker holds is skipped. Returns the job's status."""
    job = connection.execute(
        "select j.id, j.brand_id, j.task_id, j.status, j.reservation_id, r.user_id, "
        "r.idempotency_key, t.passage_id from opt_jobs j "
        "join credit_reservations r on r.id = j.reservation_id "
        "left join tasks t on t.id = j.task_id where j.id = %s",
        (job_id,),
        prepare=False,
    ).fetchone()
    if job is None:
        return "missing"
    job = dict(
        zip(
            ("id", "brand_id", "task_id", "status", "reservation_id", "user_id", "key",
             "passage_id"),
            job,
            strict=True,
        )
    )  # fmt: skip
    if job["status"] in ("succeeded", "failed"):
        return str(job["status"])
    started = connection.execute(
        "update opt_jobs set status = 'running' where id = %s and status in ('queued', 'running') "
        "returning id",
        (job_id,),
    ).fetchone()
    if started is None:  # Another worker settled it since it was read.
        return "settled"
    written: dict[str, Any] = {}

    def generate() -> Review:
        if job["task_id"] is None:
            raise NoTargetError
        pack = build_pack(connection, job["task_id"], embed)
        written["hash"] = hashlib.sha256(pack.target.text.encode()).hexdigest()
        job["passage_id"] = pack.target.id
        brand = connection.execute(
            "select coalesce(name, ''), aliases from brands where id = %s", (job["brand_id"],)
        ).fetchone()
        names = [brand[0], *brand[1]] if brand else []
        proposal, _ = guard.paid(
            lambda: writer.rewrite(pack),
            usage_of=lambda reply: reply[1],
            payer=Payer(job["user_id"], job["brand_id"]),
            purpose=ACTION,
            provider=writer.provider,
            model=writer.model,
            highest_cost=writer.highest_cost,
        )
        written["review"] = found = review(pack, proposal, names=[n for n in names if n])
        return found

    def save(transaction: Connection, found: Review) -> int:
        if found.delivered:
            _save_edits(transaction, job, written["hash"], found)
            _finish(transaction, job_id, None)
        return 1 if found.delivered else 0  # One section; 0 releases the credits.

    error: str | None = None
    try:
        rights = load(connection, job["user_id"])
        credits.run_metered(
            connection, rights, brand_id=job["brand_id"], action=ACTION, quantity=1,
            key=job["key"], generate=generate, save=save,
        )  # fmt: skip
        return "succeeded"
    except credits.GenerationInProgressError:
        return "running"
    except credits.ReservationSettledError as settled:
        error = None if settled.reservation.state == "charged" else "not_delivered"
    except credits.NothingDeliveredError:
        # Every edit was rejected by the guard: show them with their reasons, charge nothing.
        found = written["review"]
        with connection.transaction():
            _save_edits(connection, job, written["hash"], found)
        error = "all_edits_rejected"
    except SpendCapReachedError:
        error = "spend_cap_reached"
    except ProviderError as failure:
        error = failure.code
    except NoTargetError:
        error = "no_target"
    except HTTPException as refused:
        # The plan changed after the request: the feature or the credits are gone.
        _release_if_held(connection, job["reservation_id"], "plan_changed")
        error = str(refused.detail.get("code") if isinstance(refused.detail, dict) else "refused")
    except Exception:
        _release_if_held(connection, job["reservation_id"], "unexpected_error")
        _finish(connection, job_id, "unexpected_error")
        raise
    _finish(connection, job_id, error)
    log.info("rewrite_finished", job_id=str(job_id), error=error)
    return "failed" if error else "succeeded"


def _release_if_held(connection: Connection, reservation_id: UUID, reason: str) -> None:
    state = connection.execute(
        "select state from credit_reservations where id = %s", (reservation_id,)
    ).fetchone()
    if state and state[0] == "reserved":
        credits.release(connection, reservation_id, reason)


def decide(
    connection: Connection,
    *,
    brand_id: UUID,
    edit_id: UUID,
    decision: Decision,
    final_text: str | None,
    confirm: bool,
) -> dict[str, Any]:
    """The user accepts or rejects one edit, once. A rejected verdict can never be accepted; a
    flagged edit needs `confirm`; a placeholder must be filled in first. When every edit of the
    job has been rejected, the credits are refunded (BR-12), in the same transaction: the job row
    is locked first, so two rejections at once cannot both miss the last one."""
    with connection.transaction():
        locked = connection.execute(
            "select j.id from opt_jobs j join edits e on e.job_id = j.id "
            "where e.brand_id = %s and e.id = %s for update of j",
            (brand_id, edit_id),
        ).fetchone()
        if locked is None:
            raise problem(404, "edit_not_found", "We can't find this edit.")
        row = connection.execute(
            "select e.verdict, e.decision, e.proposed, e.job_id, j.reservation_id, e.question "
            "from edits e "
            "join opt_jobs j on j.id = e.job_id where e.brand_id = %s and e.id = %s "
            "for update of e",
            (brand_id, edit_id),
        ).fetchone()
        if row is None:
            raise problem(404, "edit_not_found", "We can't find this edit.")
        verdict, decided, proposed, job_id, reservation_id, question = row
        if decided is not None:
            raise problem(409, "already_decided", "You already decided on this edit.")
        text: str | None = None
        if decision == "accepted":
            if verdict == "rejected":
                raise problem(409, "edit_rejected", "Kyro rejected this edit, so it can't be used.")
            if verdict == "flagged" and not confirm:
                raise problem(409, "confirm_needed", "Check the flagged reason, then confirm.")
            text = (final_text if final_text is not None else proposed).strip()
            if not text or _PLACEHOLDER.search(text):
                raise problem(409, "evidence_needed", "Fill in each placeholder with a real fact.")
            if question is not None and _PLACEHOLDER.search(question):
                # An FAQ's question cannot be edited here: one with a fact Kyro could not verify
                # is never used (D-067).
                raise problem(409, "evidence_needed",
                              "This question has a fact Kyro could not verify. Reject it, or "
                              "rewrite again.")  # fmt: skip
        connection.execute(
            "update edits set decision = %s, decided_at = now(), final_text = %s where id = %s",
            (decision, text, edit_id),
        )
        open_row = connection.execute(
            "select count(*) filter (where verdict <> 'rejected' "
            "and (decision is null or decision = 'accepted')) from edits where job_id = %s",
            (job_id,),
        ).fetchone()
        if decision == "rejected" and open_row and open_row[0] == 0 and reservation_id:
            state = connection.execute(
                "select state from credit_reservations where id = %s", (reservation_id,)
            ).fetchone()
            if state and state[0] == "charged":
                credits.refund(connection, reservation_id, "every_edit_rejected")
    return _row(connection, edit_id)


def _row(connection: Connection, edit_id: UUID) -> dict[str, Any]:
    with connection.cursor(row_factory=dict_row) as cursor:
        found = cursor.execute("select * from edits where id = %s", (edit_id,)).fetchone()
    assert found is not None  # noqa: S101
    return found


def job_state(connection: Connection, brand_id: UUID, job_id: UUID) -> dict[str, Any] | None:
    with connection.cursor(row_factory=dict_row) as cursor:
        job = cursor.execute(
            "select j.id, j.task_id, j.status, j.error_code, j.created_at, j.finished_at, "
            "r.state as credit_state, r.credits from opt_jobs j "
            "left join credit_reservations r on r.id = j.reservation_id "
            "where j.brand_id = %s and j.id = %s",
            (brand_id, job_id),
        ).fetchone()
        if job is None:
            return None
        job["edits"] = cursor.execute(
            # Stale: the passage changed (or is gone) since the edit was written (FR-4.13).
            "select e.*, (p.text is null or encode(sha256(convert_to(p.text, 'UTF8')), 'hex') "
            "<> e.source_hash) as stale from edits e left join passages p on p.id = e.passage_id "
            "where e.job_id = %s order by e.position, e.id",
            (job_id,),
        ).fetchall()
    return job


# The API -------------------------------------------------------------------------------------

router = APIRouter(prefix="/api/brands/{brand_id}", tags=["improve"])


class GenerateRequest(Input):
    idempotency_key: str = Field(min_length=8, max_length=100, pattern=r"^[A-Za-z0-9_-]+$")


class EditOut(BaseModel):
    id: UUID
    passage_id: UUID | None
    original: str
    proposed: str
    evidence_refs: list[UUID]
    verdict: Literal["accepted", "placeholder", "flagged", "rejected"]
    reason: str | None
    why: str | None
    key_points: dict[str, Any]
    decision: Decision | None
    final_text: str | None
    decided_at: datetime | None
    created_at: datetime
    stale: bool = False  # The page changed since: regenerate before use (FR-4.13).
    kind: Literal["passage", "faq"] = "passage"
    question: str | None = None  # An FAQ pair's question (FR-4.3).
    answers: str | None = None  # The lost question the FAQ answers.


class Job(BaseModel):
    id: UUID
    task_id: UUID | None
    status: Literal["queued", "running", "succeeded", "failed"]
    error_code: str | None
    credit_state: Literal["reserved", "charged", "released", "refunded"] | None
    credits: int | None
    created_at: datetime
    finished_at: datetime | None
    edits: list[EditOut]


class DecisionRequest(Input):
    decision: Decision
    final_text: str | None = Field(default=None, max_length=4_000)
    confirm: bool = False  # Required to accept a flagged edit.

    @field_validator("*")
    @classmethod
    def storable(cls, value: Any) -> Any:
        """Replaces `Input.storable`: an edited passage may hold line breaks, never other
        control characters."""
        if isinstance(value, str):
            value = value.replace("\r\n", "\n")
        if isinstance(value, str) and not is_plain(value, lines=True):
            raise ValueError("Use plain text.")
        return value


def _job(connection: Connection, brand_id: UUID, job_id: UUID) -> Job:
    found = job_state(connection, brand_id, job_id)
    if found is None:
        raise problem(404, "job_not_found", "We can't find this job.")
    return Job.model_validate(found)


@router.post(
    "/opt-tasks/{task_id}/generate",
    status_code=202,
    operation_id="generateEdits",
    responses=responses(400, 401, 402, 403, 404, 409, 429, 503),
)
def generate_edits(
    task_id: UUID,
    body: GenerateRequest,
    brand: OwnBrand,
    user: CurrentUser,
    connection: Database,
    queue: Queue,
    settings: Annotated[Settings, Depends(get_settings)],
) -> Job:
    """API-10: rewrite the task's passage. Reserves 2 credits now; they are charged only when
    edits are delivered, and released if nothing usable comes back. The same idempotency key
    returns the same job."""
    rights = limits(connection, user)
    rights.require("improve_fixes")
    if not settings.anthropic_api_key.get_secret_value():
        raise problem(503, "writer_unavailable", "Rewriting is not switched on yet.")
    job_id = start(
        connection, rights, brand_id=brand.id, task_id=task_id,
        key=body.idempotency_key,
    )  # fmt: skip
    current = _job(connection, brand.id, job_id)
    if current.status == "queued":
        try:
            queue(jobs.GENERATE, str(job_id))
        except jobs.QueueUnavailableError:
            if not_queued(connection, job_id):
                raise problem(503, "queue_unavailable", "Try again in a minute.") from None
            # A worker started it meanwhile: the job is real, so return it.
    return _job(connection, brand.id, job_id)


@router.get("/opt-jobs/{job_id}", operation_id="getOptJob", responses=responses(401, 403, 404))
def get_job(job_id: UUID, brand: OwnBrand, user: CurrentUser, connection: Database) -> Job:
    """A generation and its edits, each with the fact guard's verdict and reason."""
    return _job(connection, brand.id, job_id)


@router.post(
    "/edits/{edit_id}/decision",
    operation_id="decideEdit",
    responses=responses(400, 401, 403, 404, 409),
)
def decide_edit(
    edit_id: UUID, body: DecisionRequest, brand: OwnBrand, user: CurrentUser, connection: Database
) -> EditOut:
    """Accept or reject one edit, once. Rejecting every edit of a generation refunds it."""
    return EditOut.model_validate(
        decide(
            connection, brand_id=brand.id, edit_id=edit_id, decision=body.decision,
            final_text=body.final_text, confirm=body.confirm,
        )
    )  # fmt: skip
