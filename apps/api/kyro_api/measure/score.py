"""Measured Score and its confidence band (FR-2.7, BR-20, Algorithms 1 and 2)."""

from collections.abc import Sequence
from dataclasses import dataclass
from math import sqrt
from typing import Literal

SCORE_VERSION = "2026-12-2"  # The band counts distinct questions (W-02, D-044).

Sentiment = Literal["promoted", "neutral", "caveated", "negative"]

# Design defaults of the SRS, adapted from geoptimizer.io with credit. Not validated (BR-1).
MENTION, CITATION, PROMINENCE, SENTIMENT = 0.35, 0.25, 0.20, 0.20
SENTIMENT_VALUES: dict[Sentiment, float] = {
    "promoted": 1.0,
    "neutral": 0.6,
    "caveated": 0.3,
    "negative": 0.0,
}
Z = 1.96


@dataclass(frozen=True)
class Run:
    """One answer. A cited business need not be named, and a named one need not be cited."""

    mentioned: bool
    cited: bool = False
    rank: int | None = None
    sentiment: Sentiment | None = None
    # Runs of one question share one place in the band (W-02). None: a question of its own.
    question: object = None

    @property
    def complete(self) -> bool:
        return not self.mentioned or (self.rank is not None and self.sentiment is not None)


@dataclass(frozen=True)
class Score:
    value: float
    low: float
    high: float
    runs: int
    mentions: int  # Runs that named the business.
    questions: int = 0  # Distinct questions: the "n" of the band (W-02).


def wilson(successes: float, trials: int, z: float = Z) -> tuple[float, float]:
    """`successes` may be a sum of per-question rates (W-02), so it need not be whole."""
    if not 0 <= successes <= trials:
        raise ValueError("successes must be between 0 and trials")
    if trials == 0:
        return 0.0, 1.0
    rate = successes / trials
    scale = 1 + z**2 / trials
    centre = (rate + z**2 / (2 * trials)) / scale
    half = z * sqrt(rate * (1 - rate) / trials + z**2 / (4 * trials**2)) / scale
    return max(0.0, centre - half), min(1.0, centre + half)


def prominence(rank: int | None) -> float:
    return 1 / sqrt(rank) if rank else 0.0


def sentiment_value(sentiment: Sentiment | None) -> float:
    return SENTIMENT_VALUES[sentiment] if sentiment else 0.0


def measured_score(runs: Sequence[Run]) -> Score | None:
    """None when there is nothing to score, or when an answer is not fully read yet. A missing
    part is never counted as zero.

    The value is Algorithm 1, the average over the runs given. Callers pass only the first
    scheduled run of each question in a week: a re-run happens because of the first answer
    (FR-2.8), and scoring it biases the result whichever way the runs are averaged (D-044, W-02).
    The band is Wilson at the mention rate with n = distinct questions, so a question given more
    than once (as in the four-week rolling score) never narrows the band like a new question."""
    if not runs or not all(run.complete for run in runs):
        return None
    total = len(runs)
    named = [run for run in runs if run.mentioned]
    questions = len(
        {run.question if run.question is not None else ("run", n) for n, run in enumerate(runs)}
    )
    rest = (
        CITATION * sum(run.cited for run in runs)
        + PROMINENCE * sum(prominence(run.rank) for run in named)
        + SENTIMENT * sum(sentiment_value(run.sentiment) for run in named)
    ) / total
    rate = len(named) / total
    # The band moves the mention rate and keeps the other parts (SRS 5.1.1).
    low, high = wilson(rate * questions, questions)
    return Score(
        value=_points(MENTION * rate + rest),
        low=_points(MENTION * low + rest),
        high=_points(MENTION * high + rest),
        runs=total,
        mentions=len(named),
        questions=questions,
    )


def _points(share: float) -> float:
    return round(100 * max(0.0, min(1.0, share)), 2)
