"""Held-out verdicts: did a change move the mention rate more than similar unchanged pages?

Algorithm 10, BR-27, BR-36, FR-8.8, D-070. The method was chosen on simulations (W-01,
`eval/w01_verdict.py`, `eval/reports/w01_verdict.md`):

1. A *unit* is one tracked question. Its change is its share of first runs that named the brand
   after the change went live, minus that share before, over every engine in the plan and every
   week in each window. Re-runs and spot-checks are not counted (D-044).
2. The net change is the mean change of the changed page's questions minus the mean change of the
   held-out pages' questions: a difference in differences. Both groups are measured in the same
   weeks on the same engines, so a week or an engine update that moves every question equally
   cancels out (the week fixed effects of a regression, on a balanced panel).
3. Its standard error comes from the spread of the questions' changes (Welch), so a question
   that moved on its own, for example after an engine changed model, widens the band instead of
   being read as an effect (Student t band). The band shown is the wider of that band and
   Algorithm 10's pooled-probe normal band, in which a pooled count of 0 or all is counted as
   (k + 1) / (n + 2) so that a few answers never look certain (Agresti-Caffo).
4. The band is at 95%, widened to 1 - 0.05 / T when T changes of the brand are under test in
   the same week (Bonferroni), so the verdict can always be read off the band.
5. Helped only when the whole band is above zero, Lower only when it is below zero, otherwise
   Unclear. Helped also needs the changed questions' own rate to have risen (and Lower to have
   fallen): otherwise Unclear. With no spread at all, Unclear without a band. Under three weekly
   snapshots after the change, Too early. Without held-out pages the
   result is a before and after observation only and is never called Helped or Lower (BR-36).

Nothing here projects a future value or claims a cause: a verdict says what was observed after
the owner published, compared with pages they left unchanged.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from math import exp, lgamma, log, sqrt
from statistics import NormalDist
from typing import Literal

METHOD_VERSION = "w01-2026-12-1"
ALPHA = 0.05
MIN_SNAPSHOTS = 3  # Weekly snapshots after the live week before any verdict (BR-36).
MIN_QUESTIONS = 2  # Questions per group needed to measure the spread of their changes.

Verdict = Literal[
    "too_early", "helped", "unclear", "lower", "no_visible_change", "higher_after", "lower_after"
]
# ended_early is set by the weekly job (kyro_api.outcomes), never by `decide`.
Reason = Literal["few_snapshots", "few_questions", "no_spread", "own_rate_opposite", "ended_early"]


@dataclass(frozen=True)
class Question:
    """One tracked question's first runs in the windows before and after the change."""

    before_named: int
    before_total: int
    after_named: int
    after_total: int

    def __post_init__(self) -> None:
        if not (0 <= self.before_named <= self.before_total) or not (
            0 <= self.after_named <= self.after_total
        ):
            raise ValueError("named answers must be between 0 and the total")

    @property
    def counted(self) -> bool:
        return self.before_total > 0 and self.after_total > 0

    @property
    def change(self) -> float:
        return self.after_named / self.after_total - self.before_named / self.before_total


@dataclass(frozen=True)
class Counts:
    """Pooled first runs of one group, for the screen's "k of n, before and after"."""

    questions: int
    before_named: int
    before_total: int
    after_named: int
    after_total: int


@dataclass(frozen=True)
class Result:
    verdict: Verdict
    evidence: Literal["held_out", "before_after"]
    reason: Reason | None
    snapshots: int
    tests: int
    level: float  # Confidence of the band after the correction for `tests` changes.
    changed: Counts
    held: Counts | None
    net: float | None  # Rate units (0.1 is 10 percentage points).
    low: float | None
    high: float | None
    se: float | None
    df: float | None  # None when the normal band of Algorithm 10 applies.
    method: str = METHOD_VERSION


# Student t, without SciPy -------------------------------------------------------------------------


def _betacf(a: float, b: float, x: float) -> float:
    """Continued fraction of the regularized incomplete beta function (modified Lentz)."""
    tiny = 1e-300
    c, d = 1.0, 1 - (a + b) * x / (a + 1)
    d = 1 / (d if abs(d) > tiny else tiny)
    h = d
    for m in range(1, 400):
        m2 = 2 * m
        for numerator in (
            m * (b - m) * x / ((a + m2 - 1) * (a + m2)),
            -(a + m) * (a + b + m) * x / ((a + m2) * (a + m2 + 1)),
        ):
            d = 1 + numerator * d
            d = 1 / (d if abs(d) > tiny else tiny)
            c = 1 + numerator / c
            c = c if abs(c) > tiny else tiny
            h *= d * c
        if abs(d * c - 1) < 1e-15:
            break
    return h


def _ibeta(a: float, b: float, x: float) -> float:
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    front = exp(lgamma(a + b) - lgamma(a) - lgamma(b) + a * log(x) + b * log(1 - x))
    if x < (a + 1) / (a + b + 2):
        return front * _betacf(a, b, x) / a
    return 1 - front * _betacf(b, a, 1 - x) / b


def t_cdf(t: float, df: float) -> float:
    tail = 0.5 * _ibeta(df / 2, 0.5, df / (df + t * t))
    return 1 - tail if t >= 0 else tail


def t_quantile(p: float, df: float) -> float:
    """The Student t quantile, by bisection on the CDF. Needs 0.5 <= p < 1 and df > 0."""
    if not 0.5 <= p < 1 or df <= 0:
        raise ValueError("need 0.5 <= p < 1 and df > 0")
    low, high = 0.0, 1e7
    if t_cdf(high, df) < p:
        raise ValueError("quantile beyond the search range")
    for _ in range(200):
        middle = (low + high) / 2
        if t_cdf(middle, df) < p:
            low = middle
        else:
            high = middle
    return (low + high) / 2


# The verdict --------------------------------------------------------------------------------------


def _pool(questions: Sequence[Question]) -> Counts:
    return Counts(
        questions=len(questions),
        before_named=sum(q.before_named for q in questions),
        before_total=sum(q.before_total for q in questions),
        after_named=sum(q.after_named for q in questions),
        after_total=sum(q.after_total for q in questions),
    )


def _cell_variance(named: int, total: int) -> float:
    """p(1 - p) / n. A cell at 0 or n has no variance by that formula, so a handful of answers
    would look certain: such a cell is counted as (k + 1) / (n + 2) (Agresti-Caffo)."""
    if named in (0, total):
        named, total = named + 1, total + 2
    p = named / total
    return p * (1 - p) / total


def _binomial_variance(group: Counts) -> float:
    """Algorithm 10, line 4, for one group: every probe treated as independent."""
    return _cell_variance(group.before_named, group.before_total) + _cell_variance(
        group.after_named, group.after_total
    )


def _spread(changes: Sequence[float]) -> float:
    """Variance of the group's mean change (sample variance over n)."""
    mean = sum(changes) / len(changes)
    return sum((x - mean) ** 2 for x in changes) / (len(changes) - 1) / len(changes)


def decide(
    changed: Sequence[Question],
    held: Sequence[Question],
    *,
    snapshots: int,
    tests: int = 1,
) -> Result:
    """The verdict of one change. `snapshots`: weekly snapshots after the live week in which
    both groups were measured. `tests`: the brand's changes under test in the same week. The
    caller keeps the groups disjoint: a question is in one group only."""
    if tests < 1 or snapshots < 0:
        raise ValueError("tests must be at least 1 and snapshots not negative")
    level = 1 - ALPHA / tests
    c = [q for q in changed if q.counted]
    h = [q for q in held if q.counted]
    pooled_c, pooled_h = _pool(c), (_pool(h) if held else None)
    evidence: Literal["held_out", "before_after"] = "held_out" if held else "before_after"

    def without_band(verdict: Verdict, reason: Reason | None, net: float | None = None) -> Result:
        return Result(verdict, evidence, reason, snapshots, tests, level, pooled_c, pooled_h,
                      net, None, None, None, None)  # fmt: skip

    if snapshots < MIN_SNAPSHOTS:
        return without_band("too_early", "few_snapshots")
    neutral: Verdict = "unclear" if held else "no_visible_change"
    if len(c) < MIN_QUESTIONS or (held and len(h) < MIN_QUESTIONS):
        return without_band(neutral, "few_questions")
    dc = [q.change for q in c]
    net = sum(dc) / len(dc)
    spread_c = _spread(dc)
    floor = _binomial_variance(pooled_c)
    spread_h = 0.0
    if pooled_h is not None:
        dh = [q.change for q in h]
        net -= sum(dh) / len(dh)
        spread_h = _spread(dh)
        floor += _binomial_variance(pooled_h)
    spread = spread_c + spread_h
    if spread == 0:
        return without_band(neutral, "no_spread", net)
    # The wider of the two bands: the questions' spread with Welch's t, and Algorithm 10's
    # pooled-probe band (normal).
    parts = [(spread_c, len(c))] + ([(spread_h, len(h))] if pooled_h is not None else [])
    welch_df = spread**2 / sum(v**2 / (n - 1) for v, n in parts if v > 0)
    welch = t_quantile(1 - (1 - level) / 2, welch_df) * sqrt(spread)
    pooled = NormalDist().inv_cdf(1 - (1 - level) / 2) * sqrt(floor)
    df: float | None
    if welch >= pooled:
        half, se, df = welch, sqrt(spread), welch_df
    else:
        half, se, df = pooled, sqrt(floor), None
    low, high = net - half, net + half
    own = sum(dc) / len(dc)  # The changed questions' own change, before the comparison.
    reason: Reason | None = None
    if pooled_h is not None:
        verdict: Verdict = "helped" if low > 0 else "lower" if high < 0 else "unclear"
        # "Helped" while the page's own rate fell (the unchanged pages fell further) would
        # mislead: such a result is Unclear, and so is "Lower" while the page's own rate rose.
        if (verdict == "helped" and own <= 0) or (verdict == "lower" and own >= 0):
            verdict, reason = "unclear", "own_rate_opposite"
    else:
        verdict = "higher_after" if low > 0 else "lower_after" if high < 0 else "no_visible_change"
    return Result(verdict, evidence, reason, snapshots, tests, level, pooled_c, pooled_h,
                  net, low, high, se, df)  # fmt: skip


def algorithm_10(
    k1: int, n1: int, k2: int, n2: int, h1: int, m1: int, h2: int, m2: int, tests: int = 1
) -> tuple[float, float, float]:
    """Algorithm 10 exactly as the SRS wrote it (pooled probes, normal band), kept to show what
    the SRS fixture gives. `decide` uses it whenever it is the wider band (D-070)."""
    p = [k1 / n1, k2 / n2, h1 / m1, h2 / m2]
    net = (p[1] - p[0]) - (p[3] - p[2])
    se = sqrt(sum(x * (1 - x) / n for x, n in zip(p, (n1, n2, m1, m2), strict=True)))
    z = NormalDist().inv_cdf(1 - ALPHA / tests / 2)
    return net, net - z * se, net + z * se
