"""Statistics around the Measured Score: CVI, rolling score, noise, re-runs, weekly slices.

FR-2.3, FR-2.5, FR-2.8, FR-2.11, Algorithms 2, 4 and 5, D-044. Every weight and limit is a design
default kept here with a version, not a validated value (CLAUDE.md Section 3.5).
"""

import hashlib
import random
from collections.abc import Sequence
from dataclasses import dataclass
from math import sqrt
from statistics import NormalDist
from uuid import UUID

from kyro_api.measure.score import Score, from_counts

STATS_VERSION = "2026-12-1"
# Measured Score, Readiness and Google presence (SRS 5.1.1). Design defaults, not fitted.
CVI_WEIGHTS = (0.50, 0.35, 0.15)
RERUN_LOW, RERUN_HIGH = 0.20, 0.80
RERUN_WINDOW = 8  # Answers that make the "recent" rate: about four weeks with re-runs.
ROLLING_WEEKS = 4
FORECAST_AFTER_WEEKS = 6  # No forecast is shown before this many weekly points (FR-2.11).


@dataclass(frozen=True)
class Band:
    value: float
    low: float
    high: float


@dataclass(frozen=True)
class Cvi(Band):
    missing: tuple[str, ...] = ()  # Parts that were unavailable and whose weight was spread.


def cvi(
    measured: Band | None,
    *,
    readiness: float | None,
    google: float | None,
    weights: tuple[float, float, float] = CVI_WEIGHTS,
) -> Cvi | None:
    """None before any measurement: then only "Readiness (estimate)" is shown. A missing part's
    weight is spread over the others in proportion. The band carries the measured part's band."""
    if abs(sum(weights) - 1) > 1e-9:
        raise ValueError("CVI weights must sum to 1")
    if measured is None:
        return None
    w_measured, w_readiness, w_google = weights
    parts = [(w_readiness, readiness, "readiness"), (w_google, google, "google")]
    present = [(weight, value) for weight, value, _ in parts if value is not None]
    total = w_measured + sum(weight for weight, _ in present)
    fixed = sum(weight * value for weight, value in present)

    def combine(score: float) -> float:
        return round((w_measured * score + fixed) / total, 2)

    return Cvi(
        combine(measured.value),
        combine(measured.low),
        combine(measured.high),
        missing=tuple(name for _, value, name in parts if value is None),
    )


def overlaps(before: Band, after: Band) -> bool:
    """Algorithm 2: a change is "within noise" while the bands overlap; only a change whose band
    does not overlap the previous one is reported or alerted (BR-10)."""
    return after.low <= before.high and before.low <= after.high


def rolling(weeks: Sequence[Score]) -> Score | None:
    """FR-2.11: the last four weekly scores pooled, each question-week counted once.
    `weeks` is oldest first."""
    recent = list(weeks)[-ROLLING_WEEKS:]
    questions = sum(week.questions for week in recent)
    if not questions:
        return None
    return from_counts(
        sum(week.mention_rate_sum for week in recent),
        questions,
        sum(week.rest * week.questions for week in recent) / questions,
        runs=sum(week.runs for week in recent),
        mentions=sum(week.mentions for week in recent),
    )


def needs_rerun(*, now: bool, recent: Sequence[bool], window: int = RERUN_WINDOW) -> bool:
    """FR-2.8: one more run when the answer flipped since the last one, or when the recent rate,
    this answer included, is between 20% and 80%. `recent` is oldest first, without this answer.
    A first answer has neither: its rate can only be 0 or 1."""
    if not recent:
        return False
    if recent[-1] != now:
        return True
    answers = [*list(recent)[-(window - 1) :], now]
    rate = sum(answers) / len(answers)
    return RERUN_LOW <= rate <= RERUN_HIGH


def day_of(prompt_id: UUID) -> int:
    """Algorithm 4: the weekday (0 is Monday) on which a question is asked. A stable hash, the same
    in every process."""
    digest = hashlib.sha1(prompt_id.bytes, usedforsecurity=False).digest()
    return int.from_bytes(digest[:8], "big") % 7


def probes_needed(before: float, after: float, *, alpha: float = 0.05, power: float = 0.80) -> int:
    """Probes in each group to detect a change from `before` to `after` with a two-sided test of
    two proportions (FR-2.11). From 30% to 50%: about 93."""
    if before == after:
        raise ValueError("the two rates must differ")
    normal = NormalDist()
    z_alpha = normal.inv_cdf(1 - alpha / 2)
    z_power = normal.inv_cdf(power)
    mean = (before + after) / 2
    spread = z_alpha * sqrt(2 * mean * (1 - mean)) + z_power * sqrt(
        before * (1 - before) + after * (1 - after)
    )
    return round(spread**2 / (after - before) ** 2)


def cluster_bootstrap(
    rates: Sequence[float], *, samples: int = 2_000, seed: int = 0, level: float = 0.95
) -> tuple[float, float]:
    """Percentile interval of the mean, resampling whole questions (W-02). Used to check the
    Wilson band in `eval/w02_bands.py`, not shown to customers."""
    if not rates:
        return 0.0, 1.0
    rng = random.Random(seed)  # noqa: S311 - a repeatable sample, not a secret
    count = len(rates)
    means = sorted(sum(rng.choices(rates, k=count)) / count for _ in range(samples))
    tail = (1 - level) / 2
    return means[int(tail * (samples - 1))], means[round((1 - tail) * (samples - 1))]
