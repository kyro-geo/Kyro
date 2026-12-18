"""What was measured, with the stored answers behind each number (API-6, API-7, API-8)."""

from datetime import date, datetime
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter
from psycopg import sql
from psycopg.rows import dict_row
from pydantic import BaseModel

from kyro_api.auth import CurrentUser
from kyro_api.brands import OwnBrand
from kyro_api.db import Database, user_transaction
from kyro_api.errors import problem, responses
from kyro_api.measure.run import STALE
from kyro_api.measure.stats import Band, overlaps

router = APIRouter(prefix="/api/brands/{brand_id}", tags=["results"])


class Progress(BaseModel):
    questions: int
    waiting: int
    answered: int
    unread: int  # Answered, but the answer could not be read for businesses yet.
    failed: int
    lost: int  # Of those waiting: sent long ago, so they can be asked again.
    failure_codes: list[str]


class PreviousScore(BaseModel):
    week: date
    measured: float
    low: float
    high: float


class EngineScore(BaseModel):
    """`measured` is null until every answer is in and read. It is never a guess."""

    engine: str
    engine_name: str
    week: date
    measured: float | None
    low: float | None
    high: float | None
    answers: int
    mentions: int
    model_id: str | None
    # The model of the engine's previous scored week, when it differs: the week is marked, since
    # a new model can move the score by itself (FR-2.11).
    previous_model_id: str | None
    # The engine's previous scored week, and how this week compares (UC-24, Algorithm 2): "up" or
    # "down" only when the two bands do not overlap; otherwise "within_noise". Null when either
    # week has no score.
    previous: PreviousScore | None
    change: Literal["up", "down", "within_noise"] | None
    computed_at: datetime | None
    progress: Progress


class Source(BaseModel):
    url: str
    title: str | None
    domain: str
    is_own: bool


class Business(BaseModel):
    name: str
    is_own: bool
    rank: int | None


class Result(BaseModel):
    prompt_id: UUID
    question: str
    funnel_stage: Literal["awareness", "consideration", "decision"] | None
    is_branded: bool
    engine: str
    run_no: int  # 1 is the weekly run, which is scored; 2 is a re-run, shown but not scored.
    status: Literal["queued", "running", "succeeded", "failed"]
    read: bool
    error_code: str | None
    answer: str | None
    answered_at: datetime | None
    model_id: str | None
    mentioned: bool | None  # Null until the answer is read.
    rank: int | None
    sentiment: str | None
    businesses: list[Business]
    sources: list[Source]


class ReadinessCheck(BaseModel):
    id: str
    category: str
    label: str
    points: float
    max_points: float
    detail: str


class SiteReadiness(BaseModel):
    score: float
    band: Literal["critical", "foundation", "good", "excellent"]
    checks: list[ReadinessCheck]
    pages_read: int
    computed_at: datetime


@router.get("/scores", operation_id="getScores", responses=responses(401, 403, 404))
def get_scores(brand: OwnBrand, user: CurrentUser, connection: Database) -> list[EngineScore]:
    """API-6: per engine, its latest week. Only the weekly first runs count here; a re-run is
    shown with the answers but never moves the score (D-044). Empty when nothing was asked."""
    with user_transaction(connection, user), connection.cursor(row_factory=dict_row) as cursor:
        rows = cursor.execute(
            """
            select r.engine, e.name as engine_name, r.week,
              -- While questions are asked again, the old score is out of date.
              case when bool_and(r.status = 'failed' or r.parsed_at is not null)
                then s.measured end as measured,
              s.ci_low as low, s.ci_high as high, coalesce(s.runs, 0) as answers,
              coalesce(s.mentions, 0) as mentions,
              s.model_id, s.computed_at,
              (select o.model_id from scores o where o.brand_id = r.brand_id
                 and o.engine = r.engine and o.week < r.week and o.model_id is not null
               order by o.week desc limit 1) as previous_model_id,
              (select jsonb_build_object('week', o.week, 'measured', o.measured,
                                         'low', o.ci_low, 'high', o.ci_high)
               from scores o where o.brand_id = r.brand_id and o.engine = r.engine
                 and o.week < r.week and o.measured is not null
               order by o.week desc limit 1) as previous,
              jsonb_build_object(
                'questions', count(*),
                'waiting', count(*) filter (where r.status in ('queued', 'running')),
                'answered', count(*) filter (where r.status = 'succeeded'),
                'unread', count(*) filter (where r.status = 'succeeded' and r.parsed_at is null),
                'failed', count(*) filter (where r.status = 'failed'),
                'lost', count(*) filter (where r.status in ('queued', 'running')
                  and r.queued_at < now() - %(stale)s::interval),
                'failure_codes', coalesce(
                  jsonb_agg(distinct r.error_code) filter (where r.error_code is not null), '[]')
              ) as progress
            from probe_runs r join engines e on e.id = r.engine
            left join scores s on s.brand_id = r.brand_id and s.engine = r.engine
              and s.week = r.week
            where r.brand_id = %(brand)s and r.spot_check_id is null and r.run_no = 1
              and r.week = (select max(l.week) from probe_runs l
                            where l.brand_id = r.brand_id and l.engine = r.engine
                              and l.spot_check_id is null)
            group by r.brand_id, r.engine, e.name, r.week, s.id
            order by r.engine
            """,
            {"brand": brand.id, "stale": STALE},
        ).fetchall()
    return [EngineScore.model_validate(row | {"change": _change(row)}) for row in rows]


def _change(row: dict[str, Any]) -> str | None:
    before, measured = row["previous"], row["measured"]
    if before is None or measured is None or row["low"] is None or row["high"] is None:
        return None
    then = Band(before["measured"], before["low"], before["high"])
    now = Band(measured, row["low"], row["high"])
    if overlaps(then, now):
        return "within_noise"
    return "up" if now.value > then.value else "down"


@router.get("/results", operation_id="getResults", responses=responses(401, 403, 404))
def get_results(brand: OwnBrand, user: CurrentUser, connection: Database) -> list[Result]:
    """API-7: per engine, its latest week. Each question with its answers, businesses and
    sources; a re-run follows its weekly run."""
    with user_transaction(connection, user), connection.cursor(row_factory=dict_row) as cursor:
        rows = cursor.execute(
            RESULTS
            + sql.SQL("""
            where r.brand_id = %(brand)s and r.spot_check_id is null
              and r.week = (select max(l.week) from probe_runs l
                            where l.brand_id = r.brand_id and l.engine = r.engine
                              and l.spot_check_id is null)
            order by p.created_at, p.id, r.engine, r.run_no
            """),
            {"brand": brand.id},
        ).fetchall()
    return [Result.model_validate(row) for row in rows]


# Each answer with its question, businesses and sources. Callers add the where and order by.
RESULTS = sql.SQL("""
            select r.spot_check_id as spot_check, p.id as prompt_id, p.text as question,
              p.funnel_stage, p.is_branded, r.engine,
              r.run_no, r.status,
              r.parsed_at is not null as read, r.error_code,
              coalesce(r.answer_text, sa.answer_text) as answer,
              r.answered_at, r.model_id, own.rank, own.sentiment,
              case when r.parsed_at is not null then own.id is not null end as mentioned,
              (select coalesce(jsonb_agg(jsonb_build_object(
                 'name', m.name, 'is_own', m.is_own, 'rank', m.rank) order by m.rank), '[]')
               from mentions m where m.run_id = r.id) as businesses,
              (select coalesce(jsonb_agg(jsonb_build_object(
                 'url', c.url, 'title', c.title, 'domain', c.domain, 'is_own', c.is_own)
                 order by c.position), '[]')
               from citations c where c.run_id = r.id) as sources
            from probe_runs r join prompts p on p.id = r.prompt_id
            left join mentions own on own.run_id = r.id and own.is_own
            left join shared_answers sa on sa.id = r.shared_answer_id
""")


@router.get("/readiness", operation_id="getSiteReadiness", responses=responses(401, 403, 404))
def get_readiness(brand: OwnBrand, user: CurrentUser, connection: Database) -> SiteReadiness:
    """API-8. A check of the site's own pages, not a measured result (BR-1)."""
    with user_transaction(connection, user), connection.cursor(row_factory=dict_row) as cursor:
        row = cursor.execute(
            """
            select r.score, r.band, r.checks, r.computed_at,
              (select count(*) from page_diagnostics d where d.crawl_id = r.crawl_id) as pages_read
            from readiness_reports r where r.brand_id = %s order by r.computed_at desc limit 1
            """,
            (brand.id,),
        ).fetchone()
    if row is None:
        raise problem(404, "not_ready", "The readiness check has not finished yet.")
    return SiteReadiness.model_validate(row)


class AccuracyClaim(BaseModel):
    """FR-2.13: a fact an answer states about the business, judged against its own site. The
    verdict is automated (BR-26) and null until judged; the quotation is from the named page."""

    id: UUID
    claim: str
    type: str
    verdict: Literal["supported", "contradicted", "unverifiable"] | None
    evidence_quote: str | None
    evidence_url: str | None
    question: str
    engine: str
    answered_at: datetime | None


@router.get("/claims", operation_id="getClaims", responses=responses(401, 403, 404))
def get_claims(brand: OwnBrand, user: CurrentUser, connection: Database) -> list[AccuracyClaim]:
    """Accuracy Check: claims from the answers of the last four weeks, contradicted first."""
    with user_transaction(connection, user), connection.cursor(row_factory=dict_row) as cursor:
        rows = cursor.execute(
            """
            select c.id, c.claim_text as claim, c.type, c.verdict, c.evidence_quote,
              pg.url as evidence_url, p.text as question, r.engine, r.answered_at
            from claims c join probe_runs r on r.id = c.run_id
            join prompts p on p.id = r.prompt_id
            left join passages s on s.id = c.evidence_passage_id
            left join pages pg on pg.id = s.page_id
            where c.brand_id = %s and r.week > current_date - 28
            order by case c.verdict when 'contradicted' then 0 when 'unverifiable' then 1
                       when 'supported' then 2 else 3 end, r.answered_at desc, c.claim_text
            limit 100
            """,
            (brand.id,),
        ).fetchall()
    return [AccuracyClaim.model_validate(row) for row in rows]
