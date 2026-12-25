"""Asks one question, reads the answer, and scores a week. Every step can be repeated safely."""

import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

import psycopg
import structlog
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from kyro_api.db import only_one
from kyro_api.measure import cache
from kyro_api.measure.engines import Answer, Citation, Engine, Market
from kyro_api.measure.parse import PARSER_VERSION, Brand, Reader, is_own_source, mentions
from kyro_api.measure.provider import ATTEMPTS, ProviderError, backoff
from kyro_api.measure.score import SCORE_VERSION, Run, Score, measured_score
from kyro_api.measure.spend import Payer, SpendCapReachedError, SpendGuard

log = structlog.stdlib.get_logger(__name__)
Connection = psycopg.Connection[Any]


def week_of(moment: datetime, timezone: str) -> date:
    """Monday of the ISO week in the user's time zone. The only place that defines a week."""
    day = moment.astimezone(ZoneInfo(timezone)).date()
    return day - timedelta(days=day.weekday())


@dataclass(frozen=True)
class Question:
    run_id: UUID
    text: str
    market: Market
    brand: Brand
    payer: Payer
    status: str
    error_code: str | None
    enabled: bool
    names_text: str | None
    parsed: bool


def load_question(connection: Connection, run_id: UUID) -> Question:
    with connection.cursor(row_factory=dict_row) as cursor:
        row = cursor.execute(
            """
            select r.status, r.error_code, e.enabled,
                   coalesce(r.raw, s.raw) ->> 'names_text' as names_text, r.parsed_at, p.text,
                   b.id as brand_id, b.user_id, b.name, b.domain, b.aliases, b.city, b.country
            from probe_runs r
            join prompts p on p.id = r.prompt_id
            join brands b on b.id = r.brand_id
            join engines e on e.id = r.engine
            left join shared_answers s on s.id = r.shared_answer_id
            where r.id = %s
            """,
            (run_id,),
        ).fetchone()
    if row is None:
        raise LookupError("probe run not found")
    return Question(
        run_id=run_id,
        text=row["text"],
        market=Market(row["country"], row["city"]),
        brand=Brand(row["name"] or row["domain"], row["domain"], tuple(row["aliases"])),
        payer=Payer(row["user_id"], row["brand_id"]),
        status=row["status"],
        error_code=row["error_code"],
        enabled=row["enabled"],
        names_text=row["names_text"],
        parsed=row["parsed_at"] is not None,
    )


def measure(
    connection: Connection,
    run_id: UUID,
    engine: Engine | None,
    reader: Reader | None,
    guard: SpendGuard,
    sleep: Callable[[float], None] = time.sleep,
) -> None:
    """Ask and read one question. `connection` must be in autocommit mode. `engine` or `reader`
    is None when this installation has no key for it: the question then fails, visibly."""
    with only_one(connection, run_id) as mine:
        if not mine:
            return
        question = load_question(connection, run_id)
        # A question that failed is asked again only after queue_week. This job may be a copy.
        # "running" here means that an earlier worker died: nobody else holds the lock.
        try:
            if question.status in ("queued", "running"):
                if not question.enabled:
                    _fail(connection, question, "engine_disabled")
                elif engine is None:
                    _fail(connection, question, "engine_not_configured")
                else:
                    _ask(connection, question, engine, guard, sleep)
                question = load_question(connection, run_id)
            if question.status == "succeeded" and not question.parsed and not question.error_code:
                if reader is None:
                    connection.execute(
                        "update probe_runs set error_code = 'parser_not_configured' where id = %s",
                        (run_id,),
                    )
                else:
                    _read(connection, question, reader, guard, sleep)
        except Exception:
            connection.execute(
                "update probe_runs set error_code = 'internal_error', status = "
                "case when status = 'succeeded' then status else 'failed' end where id = %s",
                (run_id,),
            )
            raise


def _fail(connection: Connection, question: Question, code: str) -> None:
    connection.execute(
        "update probe_runs set status = 'failed', error_code = %s where id = %s",
        (code, question.run_id),
    )
    log.warning("question_failed", error_code=code)


def _attempts[T](call: Callable[[], T], sleep: Callable[[float], None]) -> T:
    """NFR-6: up to 3 attempts with growing pauses. Each attempt holds its own money."""
    for attempt in range(1, ATTEMPTS + 1):
        try:
            return call()
        except ProviderError as error:
            if not error.retry or attempt == ATTEMPTS:
                raise
            sleep(backoff(attempt, error))
    raise AssertionError("unreachable")


def _ask(
    connection: Connection,
    question: Question,
    engine: Engine,
    guard: SpendGuard,
    sleep: Callable[[float], None],
) -> None:
    def attempt() -> Any:
        connection.execute(
            "update probe_runs set status = 'running', attempts = attempts + 1, error_code = null "
            "where id = %s",
            (question.run_id,),
        )
        return guard.paid(
            lambda: engine.ask(question.text, question.market),
            usage_of=lambda answer: answer.usage,
            payer=question.payer,
            purpose="probe",
            provider=engine.provider,
            model=engine.model,
            highest_cost=engine.highest_cost,
        )

    key = cache.key_for(connection, question.run_id)
    shared = cache.find(connection, key) if key is not None else None
    if shared is not None:
        # Already paid for by another brand's identical generic question (D-008, D-046).
        _save(
            connection, question, model_id=shared.model_id, searches=0,
            citations=shared.citations, shared_id=shared.id,
        )  # fmt: skip
        log.info("shared_answer_used", engine=engine.id)
        return

    try:
        answer = _attempts(attempt, sleep)
    except (ProviderError, SpendCapReachedError) as error:
        code = error.code if isinstance(error, ProviderError) else f"spend_cap_{error.scope}"
        _fail(connection, question, code)
        return

    with connection.transaction():
        shared_id = cache.store(connection, key, answer) if key is not None else None
        _save(
            connection, question, model_id=answer.usage.model_id, searches=answer.usage.searches,
            citations=answer.citations, shared_id=shared_id, answer=None if shared_id else answer,
        )  # fmt: skip


def _save(
    connection: Connection,
    question: Question,
    *,
    model_id: str,
    searches: int,
    citations: list[Citation],
    shared_id: UUID | None,
    answer: Answer | None = None,
) -> None:
    """Store an answer: its text here (`answer`), or a pointer to the shared copy (`shared_id`)."""
    with connection.transaction():
        connection.execute("delete from citations where run_id = %s", (question.run_id,))
        connection.execute(
            """
            update probe_runs set status = 'succeeded', answer_text = %s, raw = %s, model_id = %s,
              shared_answer_id = %s, searches = %s, answered_at = now(), error_code = null
            where id = %s
            """,
            (
                answer.text if answer else None,
                Jsonb(
                    {
                        "names_text": answer.names_text,
                        "response": answer.raw,
                        "search_suggestions": answer.search_suggestions,
                    }
                )
                if answer
                else None,
                model_id,
                shared_id,
                searches,
                question.run_id,
            ),
        )
        for position, citation in enumerate(citations, 1):
            connection.execute(
                "insert into citations (brand_id, run_id, position, url, title, domain, is_own) "
                "values (%s, %s, %s, %s, %s, %s, %s)",
                (
                    question.payer.brand_id,
                    question.run_id,
                    position,
                    citation.url,
                    citation.title,
                    citation.domain,
                    is_own_source(citation, question.brand),
                ),
            )


def _read(
    connection: Connection,
    question: Question,
    reader: Reader,
    guard: SpendGuard,
    sleep: Callable[[float], None],
) -> None:
    text = question.names_text or ""
    try:
        reading, _ = _attempts(
            lambda: guard.paid(
                lambda: reader.read(question.text, text, question.brand),
                usage_of=lambda result: result[1],
                payer=question.payer,
                purpose="parse",
                provider=reader.provider,
                model=reader.model,
                highest_cost=reader.highest_cost,
            ),
            sleep,
        )
    except (ProviderError, SpendCapReachedError) as error:
        code = error.code if isinstance(error, ProviderError) else f"spend_cap_{error.scope}"
        connection.execute(
            "update probe_runs set error_code = %s where id = %s", (code, question.run_id)
        )
        log.warning("answer_not_read", error_code=code)
        return

    with connection.transaction():
        connection.execute("delete from mentions where run_id = %s", (question.run_id,))
        for mention in mentions(text, reading, question.brand):
            connection.execute(
                "insert into mentions (brand_id, run_id, name, is_own, rank, sentiment) "
                "values (%s, %s, %s, %s, %s, %s) on conflict (run_id, name) do nothing",
                (
                    question.payer.brand_id,
                    question.run_id,
                    mention.name,
                    mention.is_own,
                    mention.rank,
                    mention.sentiment,
                ),
            )
        connection.execute(
            "update probe_runs set parsed_at = now(), parser_version = %s, error_code = null "
            "where id = %s",
            (PARSER_VERSION, question.run_id),
        )


STALE = "20 minutes"  # Longer than a job may run and wait.


def queue_week(connection: Connection, brand_id: UUID, engine_id: str, week: date) -> list[UUID]:
    """The questions to send now: new ones, and those that failed, could not be read or were lost.
    What is on its way or finished is not sent again."""
    rows = connection.execute(
        """
        insert into probe_runs (brand_id, prompt_id, engine, week)
        select brand_id, id, %s, %s from prompts where brand_id = %s and status = 'active'
          and (weekly_from is null or weekly_from <= %s)
        order by created_at, id
        on conflict (prompt_id, engine, week, run_no, spot_check_id) do update
          set status = case probe_runs.status when 'succeeded' then 'succeeded' else 'queued' end,
            attempts = 0, error_code = null, queued_at = now()
          where probe_runs.parsed_at is null and (
            probe_runs.error_code is not null or probe_runs.queued_at < now() - %s::interval)
        returning id
        """,
        (engine_id, week, brand_id, week, STALE),
    ).fetchall()
    return [run_id for (run_id,) in rows]


def score_week(connection: Connection, brand_id: UUID, engine_id: str, week: date) -> Score | None:
    """Save the score once no question is waiting. Failed questions are left out, not counted as
    zero, and an answer that could not be read leaves the week without a score."""
    with connection.transaction():
        # Two questions that end together: the later one must see the earlier one's result.
        connection.execute("select from brands where id = %s for no key update", (brand_id,))
        return _score_week(connection, brand_id, engine_id, week)


def _score_week(connection: Connection, brand_id: UUID, engine_id: str, week: date) -> Score | None:
    """Only the first scheduled run of each question is scored. A re-run happens because of the
    first answer, so scoring it would bias the score (D-044); re-runs are kept and shown."""
    with connection.cursor(row_factory=dict_row) as cursor:
        rows = cursor.execute(
            """
            select r.status, r.parsed_at is not null as parsed, r.model_id, r.prompt_id, m.rank,
                   m.sentiment,
                   m.id is not null as mentioned,
                   exists (select from citations c where c.run_id = r.id and c.is_own) as cited
            from probe_runs r left join mentions m on m.run_id = r.id and m.is_own
            where r.brand_id = %s and r.engine = %s and r.week = %s and r.spot_check_id is null
              and r.run_no = 1
            """,
            (brand_id, engine_id, week),
        ).fetchall()
    answered = [row for row in rows if row["status"] == "succeeded"]
    waiting = any(row["status"] in ("queued", "running") for row in rows)
    score = None
    if not waiting and all(row["parsed"] for row in answered):
        score = measured_score(
            [
                Run(row["mentioned"], row["cited"], row["rank"], row["sentiment"], row["prompt_id"])
                for row in answered
            ]
        )
    models = {row["model_id"] for row in answered}
    connection.execute(
        """
        insert into scores (brand_id, engine, week, measured, ci_low, ci_high, runs, mentions,
                            model_id, config_version, readiness)
        values (%(brand)s, %(engine)s, %(week)s, %(value)s, %(low)s, %(high)s, %(runs)s,
                %(mentions)s, %(model)s, %(version)s,
                (select score from readiness_reports where brand_id = %(brand)s
                 order by computed_at desc limit 1))
        on conflict (brand_id, engine, week) do update set measured = excluded.measured,
          ci_low = excluded.ci_low, ci_high = excluded.ci_high, runs = excluded.runs,
          mentions = excluded.mentions, model_id = excluded.model_id,
          config_version = excluded.config_version, readiness = excluded.readiness,
          computed_at = now()
        """,
        {
            "brand": brand_id,
            "engine": engine_id,
            "week": week,
            "value": score.value if score else None,
            "low": score.low if score else None,
            "high": score.high if score else None,
            "runs": len(answered),
            "mentions": sum(row["mentioned"] for row in answered),
            "model": ", ".join(sorted(models)) or None,
            "version": SCORE_VERSION,
        },
    )
    return score


def current_week(connection: Connection, brand_id: UUID, now: datetime | None = None) -> date:
    row = connection.execute(
        "select p.timezone from brands b join profiles p on p.id = b.user_id where b.id = %s",
        (brand_id,),
    ).fetchone()
    if row is None:
        raise LookupError("brand not found")
    return week_of(now or datetime.now(UTC), row[0])
