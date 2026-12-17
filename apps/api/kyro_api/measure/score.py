"""Measured Score and its confidence band (FR-2.7, BR-20, Algorithms 1 and 2)."""

from collections.abc import Sequence
from dataclasses import dataclass
from math import sqrt
from typing import Literal

SCORE_VERSION = "2026-12-2"  # Runs are averaged per question first (W-02, D-044).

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
    # Runs of one question are averaged before the questions are (W-02).
    # None: the run is a question of its own.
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
    questions: int = 0
    # The sum over questions of each one's mention rate: the "k" of the band, out of `questions`.
    mention_rate_sum: float = 0.0
    rest: float = 0.0  # Citation, prominence and tone, as a share, averaged over questions.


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
    part is never counted as zero. A question asked twice counts once: its runs are averaged first,
    so a re-run (FR-2.8) does not give an uncertain question more weight (W-02)."""
    if not runs or not all(run.complete for run in runs):
        return None
    groups: dict[object, list[Run]] = {}
    for number, run in enumerate(runs):
        groups.setdefault(run.question if run.question is not None else ("run", number), []).append(
            run
        )
    mention_sum = rest_sum = 0.0
    for group in groups.values():
        size = len(group)
        mention_sum += sum(run.mentioned for run in group) / size
        rest_sum += (
            CITATION * sum(run.cited for run in group)
            + PROMINENCE * sum(prominence(run.rank) for run in group if run.mentioned)
            + SENTIMENT * sum(sentiment_value(run.sentiment) for run in group if run.mentioned)
        ) / size
    return from_counts(
        mention_sum, len(groups), rest_sum / len(groups), runs=len(runs),
        mentions=sum(run.mentioned for run in runs),
    )  # fmt: skip


def from_counts(
    mention_rate_sum: float, questions: int, rest: float, *, runs: int, mentions: int
) -> Score:
    """The score and its band: the band moves the mention rate and keeps the other parts
    (SRS 5.1.1)."""
    low, high = wilson(mention_rate_sum, questions)
    return Score(
        value=_points(MENTION * mention_rate_sum / questions + rest),
        low=_points(MENTION * low + rest),
        high=_points(MENTION * high + rest),
        runs=runs,
        mentions=mentions,
        questions=questions,
        mention_rate_sum=mention_rate_sum,
        rest=rest,
    )


def _points(share: float) -> float:
    return round(100 * max(0.0, min(1.0, share)), 2)
