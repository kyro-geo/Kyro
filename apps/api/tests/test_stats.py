"""Statistics of the measurement core, written before the code (CLAUDE.md Section 10).

Hand calculations are in the comments. FR-2.3, FR-2.5, FR-2.8, FR-2.11, Algorithms 2, 4 and 5,
UT-04, UT-06, W-02, W-03.
"""

import random
from uuid import UUID

import pytest
from kyro_api.measure.score import Run, measured_score, wilson
from kyro_api.measure.stats import (
    Band,
    cluster_bootstrap,
    cvi,
    day_of,
    needs_rerun,
    overlaps,
    probes_needed,
    rolling,
)

# --- Combined Visibility Index (FR-2.3, Algorithm 5, UT-06) -------------------------------------


def test_cvi_matches_the_srs_example() -> None:
    result = cvi(Band(60, 60, 60), readiness=50, google=20)
    assert result is not None
    assert result.value == 50.5  # 0.50 * 60 + 0.35 * 50 + 0.15 * 20
    assert result.missing == ()


def test_cvi_without_google_spreads_its_weight() -> None:
    result = cvi(Band(60, 50, 70), readiness=50, google=None)
    assert result is not None
    # (0.50 * 60 + 0.35 * 50) / 0.85 = 47.5 / 0.85 = 55.882...
    assert result.value == 55.88
    assert result.missing == ("google",)
    # The band moves only the measured part: (0.50 * 50 + 17.5) / 0.85 and (0.50 * 70 + 17.5) / 0.85
    assert (result.low, result.high) == (50.0, 61.76)


def test_without_a_measurement_there_is_no_cvi() -> None:
    """Before any probe only "Readiness (estimate)" is shown."""
    assert cvi(None, readiness=50, google=20) is None


def test_cvi_without_readiness_and_google_is_the_measured_score() -> None:
    result = cvi(Band(42, 30, 55), readiness=None, google=None)
    assert result is not None
    assert (result.value, result.low, result.high) == (42, 30, 55)
    assert result.missing == ("readiness", "google")


def test_cvi_weights_are_configurable_and_must_add_up() -> None:
    result = cvi(Band(100, 100, 100), readiness=0, google=0, weights=(0.6, 0.3, 0.1))
    assert result is not None and result.value == 60
    with pytest.raises(ValueError, match="sum"):
        cvi(Band(1, 1, 1), readiness=1, google=1, weights=(0.5, 0.5, 0.5))


# --- Repeated runs of one question (W-02) --------------------------------------------------------


def test_a_re_run_does_not_give_its_question_more_weight() -> None:
    """Question a was asked twice (named once), question b once (not named). Per question first:
    a = 0.5, b = 0. Plain counting would give 1/3; per question gives 0.25."""
    runs = [
        Run(True, rank=1, sentiment="neutral", question="a"),
        Run(False, question="a"),
        Run(False, question="b"),
    ]
    score = measured_score(runs)
    assert score is not None
    # Mention 0.25, prominence (1 + 0) / 2 / 2 = 0.25, sentiment 0.6 / 2 / 2 = 0.15, citation 0.
    # 100 * (0.35 * 0.25 + 0.20 * 0.25 + 0.20 * 0.15) = 8.75 + 5 + 3 = 16.75
    assert score.value == 16.75
    assert (score.runs, score.mentions, score.questions) == (3, 1, 2)
    # The band is Wilson on 2 questions with 0.5 mentions in all.
    low, high = wilson(0.5, 2)
    assert score.low == round(100 * (0.35 * low + 0.08), 2)
    assert score.high == round(100 * (0.35 * high + 0.08), 2)


def test_without_question_ids_each_run_counts_once() -> None:
    """The Phase 1 behaviour, unchanged: one run per question."""
    runs = [Run(True, rank=1, sentiment="promoted"), Run(False)]
    score = measured_score(runs)
    # 100 * (0.35 + 0.20 + 0.20) / 2: one of two named, first, with a good word, not cited.
    assert score is not None and score.value == 37.5 and score.questions == 2


def test_wilson_accepts_a_fractional_count_and_refuses_impossible_ones() -> None:
    assert wilson(2.5, 5) == pytest.approx(wilson(1, 2), abs=0.2)
    with pytest.raises(ValueError):
        wilson(5.5, 5)


def test_cluster_bootstrap_is_repeatable_and_brackets_the_rate() -> None:
    rates = [1.0, 0.5, 0.0, 0.0, 1.0, 0.5, 0.0, 1.0, 0.0, 0.0]
    low, high = cluster_bootstrap(rates, samples=2_000, seed=7)
    assert (low, high) == cluster_bootstrap(rates, samples=2_000, seed=7)
    assert 0 <= low < sum(rates) / len(rates) < high <= 1
    assert cluster_bootstrap([], samples=10, seed=1) == (0.0, 1.0)
    assert cluster_bootstrap([0.0, 0.0, 0.0], samples=100, seed=1) == (0.0, 0.0)


# --- Weekly change and alerts (FR-2.5, FR-2.11, Algorithm 2) ------------------------------------


def test_overlapping_bands_are_within_noise() -> None:
    assert overlaps(Band(30, 10, 50), Band(45, 40, 70))
    assert overlaps(Band(30, 10, 50), Band(60, 50, 70))  # Touching counts as overlapping.
    assert not overlaps(Band(30, 10, 49.99), Band(60, 50, 70))


def test_w03_three_of_fifteen_needs_eleven_to_separate() -> None:
    """The weakness recorded in W-03: on 15 questions a rise from 3 must reach 11 to alert."""
    before = wilson(3, 15)
    separates = [k for k in range(16) if wilson(k, 15)[0] > before[1]]
    assert separates[0] == 11


# --- Rolling score (FR-2.11) ---------------------------------------------------------------------


def test_the_rolling_score_pools_the_last_four_weeks() -> None:
    weeks = [
        measured_score(
            [Run(True, rank=1, sentiment="neutral", question=q) for q in "ab"]
            + [Run(False, question=q) for q in "cd"]
        ),
        measured_score([Run(False, question=q) for q in "abcd"]),
    ]
    result = rolling([week for week in weeks if week])
    assert result is not None
    # Week 1: 2 of 4 named, rest = (0.20 * 2 + 0.20 * 0.6 * 2) / 4 = 0.16. Week 2: nothing.
    # Pooled: 2 of 8 named, rest = 0.64 / 8 = 0.08 -> 100 * (0.35 * 0.25 + 0.08) = 16.75
    assert result.value == 16.75
    assert result.questions == 8
    low, high = wilson(2, 8)
    assert (result.low, result.high) == (
        round(100 * (0.35 * low + 0.08), 2),
        round(100 * (0.35 * high + 0.08), 2),
    )
    assert rolling([]) is None


def test_the_rolling_score_uses_at_most_four_weeks() -> None:
    named = measured_score([Run(True, rank=1, sentiment="promoted", question="a")])
    missed = measured_score([Run(False, question="a")])
    assert named and missed
    result = rolling([missed, named, named, named, named])  # Oldest first.
    # Named first with a good word, never cited: 100 * (0.35 + 0.20 + 0.20) = 75.
    assert result is not None and result.value == 75


# --- Re-run rule and weekly slices (FR-2.8, Algorithm 4, UT-04) ---------------------------------


def test_a_flipped_answer_is_asked_again() -> None:
    assert needs_rerun(now=True, recent=[False])
    assert needs_rerun(now=False, recent=[True])


def test_an_uncertain_question_is_asked_again() -> None:
    # Rate over this run and the earlier ones: 2 of 4 = 0.5.
    assert needs_rerun(now=True, recent=[True, False, False])


def test_a_stable_question_is_not_asked_again() -> None:
    # 1 of 10 = 0.1, and this answer agrees with the last one.
    assert not needs_rerun(now=False, recent=[False] * 8 + [True, False])
    assert not needs_rerun(now=True, recent=[True, True, True, True])


def test_a_first_answer_is_not_asked_again() -> None:
    """With one answer the rate is 0 or 1; nothing has flipped yet."""
    assert not needs_rerun(now=True, recent=[])
    assert not needs_rerun(now=False, recent=[])


def test_the_rate_uses_a_window_of_recent_answers() -> None:
    # Eight old "named" then four recent "not named", this one "not named": the last 4 are 0 of 4.
    assert not needs_rerun(now=False, recent=[True] * 8 + [False] * 3, window=4)


def test_rerun_rate_averages_about_1_3_runs_in_a_realistic_mix() -> None:
    """A sanity check on the cost model's 1.3 runs a week, not a proof: questions whose true
    rate is 0, 1 or in between, in the proportions of a small business panel."""
    rng = random.Random(3)  # noqa: S311 - a fixed sample, not a secret
    truths = [0.0] * 30 + [1.0] * 5 + [0.1] * 5 + [0.5] * 5 + [0.9] * 5
    runs = 0
    weeks = 12
    for truth in truths:
        history: list[bool] = []
        for _ in range(weeks):
            now = rng.random() < truth
            runs += 1
            if needs_rerun(now=now, recent=history):
                runs += 1
            history.append(now)
    assert 1.0 <= runs / (len(truths) * weeks) <= 1.35


def test_each_question_has_one_fixed_day() -> None:
    question = UUID("00000000-0000-0000-0000-000000000001")
    assert day_of(question) == day_of(question)
    days = [day_of(UUID(int=number)) for number in range(7_000)]
    assert set(days) == set(range(7))
    # No day carries more than 20% of the questions (O-2).
    assert max(days.count(day) for day in range(7)) / len(days) < 0.2


# --- Probes needed (FR-2.11) ---------------------------------------------------------------------


def test_probes_needed_matches_the_srs_example() -> None:
    """About 93 per group to detect a rise from 30% to 50% at 80% power."""
    assert probes_needed(0.30, 0.50) == 93
    with pytest.raises(ValueError):
        probes_needed(0.3, 0.3)
