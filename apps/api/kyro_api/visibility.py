"""The Combined Visibility Index (FR-2.3, BR-1, Algorithm 5, D-044, D-115).

CVI = 0.50 x Measured + 0.35 x Readiness + 0.15 x Google presence. Every part is a stored result.
A part that Kyro does not have is named, and its weight is spread over the others, as the SRS says;
nothing is guessed. Google presence needs a search results provider (Q-023), so it is missing today.

Measured is the plain mean of the engines scored in the latest week ("across tracked engines"). Its
band is the mean of the engines' lower ends and of their upper ends: the band the mean would have if
the engines erred together. They are asked the same questions, so this is the careful choice.
"""

from datetime import date, datetime, timedelta
from statistics import fmean
from typing import Any, Literal

from fastapi import APIRouter
from pydantic import BaseModel

from kyro_api.auth import CurrentUser
from kyro_api.brands import OwnBrand
from kyro_api.db import Database, user_transaction
from kyro_api.errors import responses
from kyro_api.measure.stats import CVI_WEIGHTS, Band, cvi, overlaps
from kyro_api.results import EngineScore, get_scores

router = APIRouter(prefix="/api/brands/{brand_id}", tags=["results"])

Part = Literal["readiness", "google"]


class Weights(BaseModel):
    measured: float
    readiness: float
    google: float


class IndexValue(BaseModel):
    week: date
    value: float
    low: float
    high: float


class Visibility(BaseModel):
    index: IndexValue | None  # Null before any engine has a score.
    measured: float | None  # The mean over `engines`.
    readiness: float | None
    google: float | None  # Null: not measured (Q-023).
    weights: Weights
    missing: list[Part]  # Parts whose weight was spread over the others.
    engines: list[str]  # Names of the engines in the mean.
    left_out: list[str]  # Asked, but without a score for that week yet.
    # The week before, only when the same engines were scored and a readiness check existed.
    previous: IndexValue | None
    change: Literal["up", "down", "within_noise"] | None  # Algorithm 2.
    computed_at: datetime | None


def _readiness(connection: Any, brand_id: Any, before: date | None = None) -> float | None:
    """The latest check, or the latest one made before `before`."""
    row = connection.execute(
        "select score from readiness_reports where brand_id = %(b)s "
        "and (%(t)s::date is null or computed_at < %(t)s::date) order by computed_at desc limit 1",
        {"b": brand_id, "t": before},
    ).fetchone()
    return float(row[0]) if row else None


def _mean(bands: list[Band]) -> Band | None:
    if not bands:
        return None
    return Band(
        fmean(b.value for b in bands), fmean(b.low for b in bands), fmean(b.high for b in bands)
    )


def _scored(score: EngineScore) -> bool:
    return None not in (score.measured, score.low, score.high)


def _previous(scores: list[EngineScore]) -> tuple[date, Band] | None:
    """The same engines, all in one earlier week. Anything else is not comparable."""
    earlier = [s.previous for s in scores]
    weeks = {p.week for p in earlier if p}
    if len(weeks) != 1 or None in earlier:
        return None
    mean = _mean([Band(p.measured, p.low, p.high) for p in earlier if p])
    return (weeks.pop(), mean) if mean else None


@router.get("/visibility", operation_id="getVisibility", responses=responses(401, 403, 404))
def get_visibility(brand: OwnBrand, user: CurrentUser, connection: Database) -> Visibility:
    scores = get_scores(brand, user, connection)
    week = max((s.week for s in scores if _scored(s)), default=None)
    counted = [s for s in scores if s.week == week and _scored(s)]
    measured = _mean([Band(s.measured or 0, s.low or 0, s.high or 0) for s in counted])
    google = None
    before = _previous(counted) if counted else None
    with user_transaction(connection, user):
        readiness = _readiness(connection, brand.id)
        then = _readiness(connection, brand.id, before[0] + timedelta(days=7)) if before else None
    now = cvi(measured, readiness=readiness, google=google)
    previous: IndexValue | None = None
    change: Literal["up", "down", "within_noise"] | None = None
    # Both weeks need the same parts, or the difference would come from the formula.
    if now and before and (then is None) == (readiness is None):
        earlier = cvi(before[1], readiness=then, google=google)
        assert earlier is not None  # noqa: S101 - a band was given
        previous = IndexValue(
            week=before[0], value=earlier.value, low=earlier.low, high=earlier.high
        )
        if overlaps(earlier, now):
            change = "within_noise"
        else:
            change = "up" if now.value > earlier.value else "down"
    parts: list[tuple[Part, float | None]] = [("readiness", readiness), ("google", google)]
    missing = [name for name, value in parts if value is None]
    return Visibility(
        index=IndexValue(week=week, value=now.value, low=now.low, high=now.high)
        if now and week
        else None,
        measured=round(measured.value, 2) if measured else None,
        readiness=readiness,
        google=google,
        weights=Weights(measured=CVI_WEIGHTS[0], readiness=CVI_WEIGHTS[1], google=CVI_WEIGHTS[2]),
        missing=missing,
        engines=[s.engine_name for s in counted],
        left_out=[s.engine_name for s in scores if s not in counted],
        previous=previous,
        change=change,
        computed_at=max((s.computed_at for s in counted if s.computed_at), default=None),
    )
