"""AI visibility and Share of Voice (FR-3.2, API-51, Algorithm 16, D-009, D-055), and Where they
win (FR-3.2, FT-59). Every number is read from `sov_snapshots`, which counts stored answers; Where
they win reads the stored answers themselves."""

from datetime import date, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query
from psycopg.rows import dict_row
from pydantic import BaseModel

from kyro_api.auth import CurrentUser
from kyro_api.brands import OwnBrand, limits
from kyro_api.db import Database, user_transaction
from kyro_api.errors import problem, responses
from kyro_api.measure.sov import WEEKS, Share, names, standings, trend
from kyro_api.text import fold

router = APIRouter(prefix="/api/brands/{brand_id}", tags=["competitors"])

FEATURE = "share_of_voice"
ENGINES = ("chatgpt", "gemini", "perplexity", "claude")


class Point(BaseModel):
    week: date
    k: int
    n: int
    share: float  # 0 to 1.
    low: float  # Wilson 95% band (D-055).
    high: float


class Business(BaseModel):
    competitor_id: UUID | None  # None for the owner.
    name: str
    is_own: bool
    series: list[Point | None]  # One per week in `weeks`; None where it was not counted.
    current: Point | None
    change_points: int | None  # Latest minus earliest in the window, in whole points.
    change: Literal["up", "down", "within_noise"] | None
    rank: int | None
    rank_within_noise: bool


class Marker(BaseModel):
    engine: str
    changed_on: date
    from_model: str
    to_model: str


class ShareOfVoice(BaseModel):
    engine: str  # "all" or an engine of the plan.
    engines: list[str]  # What the engine filter offers on this plan.
    weeks: list[date]  # The last weekly snapshots, oldest first; at most 8, all of `counted`.
    counted: list[str]  # The engines whose answers every week of the window counts.
    # Older snapshots exist but counted other engines (an engine down, a plan change): they are
    # left out rather than compared (D-055).
    earlier_left_out: bool
    # Questions the latest week of "all engines" leaves out, because an engine did not answer
    # them; 0 for one engine (D-055).
    questions_left_out: int
    businesses: list[Business]  # Sorted by current share, highest first.
    leader: Business | None
    leader_within_noise: bool  # The leader's band overlaps the next business's band.
    markers: list[Marker]  # Model changes inside the window (BR-23).
    data_as_of: datetime | None


class Win(BaseModel):
    prompt_id: UUID
    question: str
    competitors: list[str]  # Tracked competitors named where the owner was not.
    engines: list[str]  # Engines whose answer shows it.


class WhereTheyWin(BaseModel):
    engine: str
    week: date | None  # The latest week that Share of Voice counted for the chosen engine.
    wins: list[Win]


def _engines(connection: Database, user: UUID, engine: str) -> tuple[list[str], str | None]:
    rights = limits(connection, user)
    rights.require(FEATURE)
    offered = ["all", *rights.engines]
    if engine not in offered:
        # Claude on Starter is a lock, not a typo (FR-3.2): name the plan that has it.
        if engine in ENGINES:
            plan = next((p for p in rights.catalog if engine in p.engines), None)
            raise problem(
                402, "plan_required", f"This starts on the {plan.name if plan else 'next'} plan.",
                required_plan=plan.id if plan else None,
            )  # fmt: skip
        raise problem(404, "engine_not_found", "We don't measure this engine.")
    return offered, None if engine == "all" else engine


@router.get("/sov", operation_id="getShareOfVoice", responses=responses(401, 402, 403, 404))
def get_share_of_voice(
    brand: OwnBrand,
    user: CurrentUser,
    connection: Database,
    engine: Annotated[str, Query(max_length=20)] = "all",
) -> ShareOfVoice:
    offered, chosen = _engines(connection, user, engine)
    with user_transaction(connection, user), connection.cursor(row_factory=dict_row) as cursor:
        # The owner's rows decide the window: the latest weeks that counted the same engines.
        own = cursor.execute(
            "select week, engines, left_out from sov_snapshots where brand_id = %s "
            "and engine is not distinct from %s and competitor_id is null order by week desc",
            (brand.id, chosen),
        ).fetchall()
        weeks: list[date] = []
        left_out = False
        # Weeks that counted an engine this plan does not show (Claude after a downgrade) are not
        # shown either.
        while own and not set(own[0]["engines"]) <= set(offered):
            own.pop(0)
            left_out = True
        for row in own[:WEEKS]:
            if row["engines"] != own[0]["engines"]:
                left_out = True
                break
            weeks.insert(0, row["week"])
        # These need only the weeks above, so they go out together: one round trip.
        names = connection.cursor(row_factory=dict_row)
        models = connection.cursor(row_factory=dict_row)
        with connection.pipeline():
            cursor.execute(
                """
                select s.competitor_id, s.week, s.k, s.n, s.questions, s.answered_through
                from sov_snapshots s
                where s.brand_id = %(brand)s and s.engine is not distinct from %(engine)s
                  and s.week = any(%(weeks)s) and s.engines = %(engines)s
                  and (s.competitor_id is null or s.competitor_id in (
                       select id from competitors where brand_id = %(brand)s
                         and status = 'active'))
                """,
                {"brand": brand.id, "engine": chosen, "weeks": weeks,
                 "engines": own[0]["engines"] if own else []},
            )  # fmt: skip
            names.execute(
                "select id, coalesce(name, domain) as name from competitors "
                "where brand_id = %s and status = 'active' order by created_at, id",
                (brand.id,),
            )
            if weeks:
                models.execute(
                    "select engine, changed_on, from_model, to_model from model_markers "
                    "where engine = any(%s) and changed_on between %s and %s "
                    "order by changed_on, engine",
                    (own[0]["engines"], weeks[0], weeks[-1] + timedelta(days=6)),
                )
        rows = cursor.fetchall()
        tracked = names.fetchall()
        markers = models.fetchall() if weeks else []
    found: dict[tuple[UUID | None, date], Share] = {
        (row["competitor_id"], row["week"]): Share(row["k"], row["n"], row["questions"])
        for row in rows
    }
    keys: list[tuple[UUID | None, str]] = [(None, brand.name or brand.domain)]
    keys += [(row["id"], row["name"]) for row in tracked]
    trends = {key: trend([found.get((key, week)) for week in weeks]) for key, _ in keys}
    # Only the latest week is "now": a business without a row for it has no current share.
    latest = {key: found.get((key, weeks[-1])) for key, _ in keys} if weeks else {}
    current = {key: share for key, share in latest.items() if share is not None}
    places = standings(current)
    businesses = [
        Business(
            competitor_id=key,
            name=name,
            is_own=key is None,
            series=[_point(week, found.get((key, week))) for week in weeks],
            current=_point(weeks[-1], current.get(key)) if weeks else None,
            change_points=trends[key].change_points if key in current else None,
            change=trends[key].change if key in current else None,
            rank=places[key].rank if key in places else None,
            rank_within_noise=places[key].within_noise if key in places else False,
        )
        for key, name in keys
    ]
    businesses.sort(key=lambda b: b.rank if b.rank is not None else len(businesses) + 1)
    leader = businesses[0] if businesses and businesses[0].rank == 1 else None
    return ShareOfVoice(
        engine=engine,
        engines=offered,
        weeks=weeks,
        counted=own[0]["engines"] if own else [],
        earlier_left_out=left_out,
        questions_left_out=own[0]["left_out"] if own else 0,
        businesses=businesses,
        leader=leader,
        leader_within_noise=bool(leader and leader.rank_within_noise),
        markers=[Marker.model_validate(row) for row in markers],
        data_as_of=max((row["answered_through"] for row in rows), default=None),
    )


def _point(week: date, share: Share | None) -> Point | None:
    if share is None:
        return None
    band = share.band
    return Point(week=week, k=share.k, n=share.n, share=band.value, low=band.low, high=band.high)


@router.get(
    "/where-they-win", operation_id="getWhereTheyWin", responses=responses(401, 402, 403, 404)
)
def get_where_they_win(
    brand: OwnBrand,
    user: CurrentUser,
    connection: Database,
    engine: Annotated[str, Query(max_length=20)] = "all",
) -> WhereTheyWin:
    """FT-59: only questions whose answer named a tracked competitor and not the owner, in the
    latest week that Share of Voice counted for this engine, so both read the same answers."""
    offered, chosen = _engines(connection, user, engine)
    with user_transaction(connection, user), connection.cursor(row_factory=dict_row) as cursor:
        latest = cursor.execute(
            "select week, engines from sov_snapshots where brand_id = %s "
            "and engine is not distinct from %s and competitor_id is null "
            "and engines <@ %s order by week desc limit 1",
            (brand.id, chosen, offered),
        ).fetchone()
        week, engines = (latest["week"], latest["engines"]) if latest else (None, [])
        tracked = cursor.execute(
            "select coalesce(name, domain) as label, name, aliases, domain from competitors "
            "where brand_id = %s and status = 'active' order by created_at, id",
            (brand.id,),
        ).fetchall()
        answers = (
            cursor.execute(
                """
                select r.prompt_id, p.text as question, r.engine,
                  exists (select from mentions m where m.run_id = r.id and m.is_own) as names_own,
                  coalesce(r.raw ->> 'names_text', s.raw ->> 'names_text', r.answer_text,
                           s.answer_text) as text
                from probe_runs r join prompts p on p.id = r.prompt_id
                left join shared_answers s on s.id = r.shared_answer_id
                where r.brand_id = %s and r.week = %s and r.run_no = 1
                  and r.spot_check_id is null and r.status = 'succeeded'
                  and r.parsed_at is not null and not p.is_branded and r.engine = any(%s)
                order by p.created_at, p.id, r.engine
                """,
                (brand.id, week, engines),
            ).fetchall()
            if week
            else []
        )
    wins: dict[UUID, Win] = {}
    for answer in answers:
        if answer["names_own"]:
            continue
        text = fold(answer["text"] or "")
        named = [
            row["label"]
            for row in tracked
            if names(text, [row["name"] or "", *row["aliases"], row["domain"]])
        ]
        if not named:
            continue
        win = wins.setdefault(
            answer["prompt_id"], Win(prompt_id=answer["prompt_id"], question=answer["question"],
                                     competitors=[], engines=[]),
        )  # fmt: skip
        win.competitors.extend(name for name in named if name not in win.competitors)
        win.engines.append(answer["engine"])
    return WhereTheyWin(engine=engine, week=week, wins=list(wins.values()))
