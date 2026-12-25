"""Pins and spot-checks (FR-2.12, FR-2.16, API-9): up to five pinned questions asked again at once
on every engine of the plan. They use no credits, are counted against the plan's spot-checks a
month, and are never scored: a spot-check is chosen after seeing answers, so scoring it would bias
the weekly score (D-044)."""

from datetime import datetime, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Path
from psycopg import sql
from psycopg.rows import dict_row
from pydantic import BaseModel, Field

from kyro_api import jobs
from kyro_api.auth import CurrentUser
from kyro_api.brands import (
    Input,
    OwnBrand,
    QuestionText,
    Queue,
    engines_for,
    limits,
    questions_elsewhere,
)
from kyro_api.db import Database, user_transaction
from kyro_api.errors import problem, responses
from kyro_api.measure.questions import is_branded, normalized, stage_of
from kyro_api.measure.run import current_week
from kyro_api.results import RESULTS, Result
from kyro_api.settings import Settings, get_settings

router = APIRouter(prefix="/api/brands/{brand_id}", tags=["ai queries"])

FEATURE = "ai_queries"  # "snapshot" on Free: pins and spot-checks are locked there.
METRIC = "spot_checks_month"
MOST = 5


class Pin(BaseModel):
    pinned: bool


class SpotCheckRequest(BaseModel):
    prompt_ids: list[UUID] = Field(min_length=1, max_length=MOST)
    # The same key from a retry returns the first spot-check and counts once.
    idempotency_key: str = Field(min_length=8, max_length=100, pattern=r"^[A-Za-z0-9_-]+$")


class SpotCheck(BaseModel):
    id: UUID
    created_at: datetime
    engines: list[str]
    results: list[Result]


@router.put(
    "/prompts/{prompt_id}/pin",
    status_code=204,
    operation_id="pinQuestion",
    responses=responses(401, 402, 403, 404),
)
def pin_question(
    body: Pin,
    brand: OwnBrand,
    user: CurrentUser,
    connection: Database,
    prompt_id: Annotated[UUID, Path()],
) -> None:
    limits(connection, user).require(FEATURE)
    with connection.transaction():
        row = connection.execute(
            "update prompts set pinned = %s where id = %s and brand_id = %s "
            "and status <> 'removed' returning id",
            (body.pinned, prompt_id, brand.id),
        ).fetchone()
    if row is None:
        raise problem(404, "question_not_found", "We can't find this question.")


@router.post(
    "/spot-checks",
    status_code=202,
    operation_id="startSpotCheck",
    responses=responses(401, 402, 403, 404, 409, 429, 503),
)
def start_spot_check(
    body: SpotCheckRequest,
    brand: OwnBrand,
    user: CurrentUser,
    connection: Database,
    queue: Queue,
    settings: Annotated[Settings, Depends(get_settings)],
) -> SpotCheck:
    rights = limits(connection, user)
    rights.require(FEATURE)
    engines = engines_for(connection, user, settings)
    if not engines:
        raise problem(503, "engine_unavailable", "Measuring is not switched on yet.")
    wanted = list(dict.fromkeys(body.prompt_ids))
    usage_key = f"spot_check:{brand.id}:{body.idempotency_key}"
    runs: list[UUID] = []
    with connection.transaction():
        connection.execute("select private.lock_account(%s)", (user,))
        existing = connection.execute(
            "select id, prompt_ids from spot_checks where brand_id = %s and idempotency_key = %s",
            (brand.id, body.idempotency_key),
        ).fetchone()
        if existing is not None:
            if set(existing[1]) != set(wanted):
                raise problem(
                    409, "key_reused", "This request was already used for other questions."
                )
            spot_check_id = existing[0]
        else:
            found = connection.execute(
                "select count(*) from prompts where brand_id = %s and id = any(%s) "
                "and status = 'active' and pinned",
                (brand.id, wanted),
            ).fetchone()
            if not found or found[0] != len(wanted):
                raise problem(409, "not_pinned", "Pin the questions to check, then try again.")
            rights.use(connection, METRIC, key=usage_key)
            spot_check_id, runs = _insert(
                connection, brand.id, wanted, engines, body.idempotency_key
            )
    _send(connection, queue, user, usage_key, runs)
    return _spot_checks(connection, user, brand.id, spot_check_id)[0]


def _insert(
    connection: Database, brand_id: UUID, prompts: list[UUID], engines: list[str], key: str
) -> tuple[UUID, list[UUID]]:
    """The spot-check and its runs, one for each question and engine. In a transaction."""
    row = connection.execute(
        "insert into spot_checks (brand_id, prompt_ids, engines, idempotency_key) "
        "values (%s, %s, %s, %s) returning id",
        (brand_id, prompts, engines, key),
    ).fetchone()
    assert row is not None  # noqa: S101 - an insert returns its row
    runs = connection.execute(
        "insert into probe_runs (brand_id, prompt_id, engine, week, spot_check_id) "
        "select %s, p, e, %s, %s from unnest(%s::uuid[]) p, unnest(%s::text[]) e returning id",
        (brand_id, current_week(connection, brand_id), row[0], prompts, engines),
    ).fetchall()
    return row[0], [run_id for (run_id,) in runs]


def _send(connection: Database, queue: Queue, user: UUID, usage_key: str, runs: list[UUID]) -> bool:
    """False when nothing could be sent. Then nothing was asked, so it does not count."""
    for number, run in enumerate(runs):
        try:
            queue(jobs.MEASURE, str(run))
        except jobs.QueueUnavailableError:
            connection.execute(
                "update probe_runs set status = 'failed', error_code = 'queue_unavailable' "
                "where id = any(%s) and status = 'queued'",
                (runs[number:],),
            )
            if number == 0:
                connection.execute(
                    "select private.release_allowance(%s, %s, %s)", (user, METRIC, usage_key)
                )
                return False
            break
    return True


class NewQuery(Input):
    text: QuestionText
    idempotency_key: str = Field(min_length=8, max_length=100, pattern=r"^[A-Za-z0-9_-]+$")


class Tested(BaseModel):
    spot_check: SpotCheck
    tracked: bool  # False when the plan has no room: it is asked once, and paused.


def _tested(connection: Database, brand_id: UUID, key: str) -> tuple[UUID, str, str] | None:
    """What an earlier request with this key made: the spot-check, its question and its status."""
    return connection.execute(
        "select c.id, p.normalized_text, p.status from spot_checks c "
        "join prompts p on p.id = c.prompt_ids[1] "
        "where c.brand_id = %s and c.idempotency_key = %s",
        (brand_id, key),
    ).fetchone()


@router.post(
    "/prompts/test",
    status_code=202,
    operation_id="testNewQuery",
    responses=responses(400, 401, 402, 403, 404, 409, 429, 503),
)
def test_new_query(
    body: NewQuery,
    brand: OwnBrand,
    user: CurrentUser,
    connection: Database,
    queue: Queue,
    settings: Annotated[Settings, Depends(get_settings)],
) -> Tested:
    """Asks a new question now, as one spot-check, and tracks it weekly from next week when the
    plan has room (D-118). This first answer is shown and never scored (BR-22, D-044)."""
    limits(connection, user).require(FEATURE)
    engines = engines_for(connection, user, settings)
    if not engines:
        raise problem(503, "engine_unavailable", "Measuring is not switched on yet.")
    key = normalized(body.text)
    if not key:
        raise problem(400, "empty_question", "Write the question in words.")
    usage_key = ""
    runs: list[UUID] = []
    with connection.transaction():
        # The same lock order as billing: the account's question pool, then the account. The
        # plan and the brand are read after both, because either can change while this waits.
        elsewhere = questions_elsewhere(connection, user, brand.id)
        connection.execute("select private.lock_account(%s)", (user,))
        again = _tested(connection, brand.id, body.idempotency_key)
        if again is None:
            rights = limits(connection, user)
            rights.require(FEATURE)
            live = connection.execute(
                "select 1 from brands where id = %s and status = 'active' "
                "and archived_at is null", (brand.id,)
            ).fetchone()  # fmt: skip
            if live is None:
                raise problem(409, "not_measured", "Finish your setup first.")
            known = connection.execute(
                "select status from prompts where brand_id = %s and normalized_text = %s "
                "and status <> 'removed'",
                (brand.id, key),
            ).fetchone()
            if known is not None:
                raise problem(
                    409,
                    "question_exists",
                    "You already track this question. Pin it to check it now."
                    if known[0] == "active"
                    else "This question is already in your list, but paused.",
                )
            here = connection.execute(
                "select count(*) from prompts where brand_id = %s "
                "and status in ('suggested', 'active')",
                (brand.id,),
            ).fetchone()
            limit = rights.limit("questions")
            tracked = limit is None or elsewhere + (here[0] if here else 0) < limit
            names = [name for name in (brand.name, *brand.aliases) if name]
            row = connection.execute(
                "insert into prompts (brand_id, text, normalized_text, funnel_stage, is_branded, "
                "source, status, pause_reason, activated_at, weekly_from) "
                "values (%s, %s, %s, %s, %s, 'user', %s, %s, now(), %s) returning id",
                (
                    brand.id, body.text, key, stage_of(body.text), is_branded(body.text, names),
                    "active" if tracked else "paused", None if tracked else "plan_limit",
                    current_week(connection, brand.id) + timedelta(days=7),
                ),
            ).fetchone()  # fmt: skip
            assert row is not None  # noqa: S101 - an insert returns its row
            prompt_id = row[0]
            # Keyed by the question made here, because a released key cannot be used again.
            usage_key = f"spot_check:new:{prompt_id}"
            rights.use(connection, METRIC, key=usage_key)
            spot_check_id, runs = _insert(
                connection, brand.id, [prompt_id], engines, body.idempotency_key
            )
    if again is None:
        if not _send(connection, queue, user, usage_key, runs):
            # Nothing was asked: take all of it back, so that the same request can be tried again.
            with connection.transaction():
                connection.execute("delete from probe_runs where id = any(%s)", (runs,))
                connection.execute("delete from spot_checks where id = %s", (spot_check_id,))
                connection.execute("delete from prompts where id = %s", (prompt_id,))
            raise problem(503, "queue_unavailable", "This could not be asked now. Try again later.")
    else:
        spot_check_id, asked, status = again
        if asked != key:
            raise problem(409, "key_reused", "This request was already used for another text.")
        tracked = status == "active"
    return Tested(
        spot_check=_spot_checks(connection, user, brand.id, spot_check_id)[0], tracked=tracked
    )


@router.get("/spot-checks", operation_id="listSpotChecks", responses=responses(401, 403, 404))
def list_spot_checks(brand: OwnBrand, user: CurrentUser, connection: Database) -> list[SpotCheck]:
    """The latest ten spot-checks, newest first, each with its answers."""
    return _spot_checks(connection, user, brand.id)


def _spot_checks(
    connection: Database, user: UUID, brand_id: UUID, only: UUID | None = None
) -> list[SpotCheck]:
    with user_transaction(connection, user), connection.cursor(row_factory=dict_row) as cursor:
        checks = cursor.execute(
            "select id, created_at, engines from spot_checks where brand_id = %s "
            "and (%s::uuid is null or id = %s) order by created_at desc limit 10",
            (brand_id, only, only),
        ).fetchall()
        rows = cursor.execute(
            RESULTS
            + sql.SQL(
                "where r.brand_id = %(brand)s and r.spot_check_id = any(%(ids)s) "
                "order by p.created_at, p.id, r.engine"
            ),
            {"brand": brand_id, "ids": [check["id"] for check in checks]},
        ).fetchall()
    return [
        SpotCheck(
            **check,
            results=[
                Result.model_validate(row) for row in rows if row["spot_check"] == check["id"]
            ],
        )
        for check in checks
    ]
