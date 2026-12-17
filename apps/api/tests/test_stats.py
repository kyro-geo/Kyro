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
    for weights in ((0.5, 0.5, 0.5), (0.0, 1.0, 0.0), (1.2, -0.1, -0.1)):
        with pytest.raises(ValueError, match="sum to 1"):
            cvi(Band(1, 1, 1), readiness=None, google=None, weights=weights)


# --- Repeated runs of one question (W-02) --------------------------------------------------------


def test_a_re_run_counts_as_a_run_but_not_as_a_question() -> None:
    """Question a given twice (named once), question b once (not named), as in the 4-week
    rolling score. The value is the average over the runs given; the band counts 2 questions, not
    3 runs (W-02, D-044). The weekly score never receives re-runs (D-044)."""
    runs = [
        Run(True, rank=1, sentiment="neutral", question="a"),
        Run(False, question="a"),
        Run(False, question="b"),
    ]
    score = measured_score(runs)
    assert score is not None
    # Mention 1/3, prominence 1/3, sentiment 0.6/3, citation 0:
    # 100 * (0.35 + 0.20 + 0.12) / 3 = 22.33
    assert score.value == 22.33
    assert (score.runs, score.mentions, score.questions) == (3, 1, 2)
    low, high = wilson(2 / 3, 2)  # The rate of 1/3 on 2 questions.
    rest = 0.32 / 3
    assert score.low == round(100 * (0.35 * low + rest), 2)
    assert score.high == round(100 * (0.35 * high + rest), 2)
    # Narrower if the re-run were counted as a third question.
    assert wilson(1, 3)[1] - wilson(1, 3)[0] < high - low


def test_without_question_ids_each_run_counts_once() -> None:
    """The Phase 1 behaviour, unchanged: one run per question."""
    runs = [Run(True, rank=1, sentiment="promoted"), Run(False)]
    score = measured_score(runs)
    # 100 * (0.35 + 0.20 + 0.20) / 2: one of two named, first, with a good word, not cited.
    assert score is not None and score.value == 37.5 and score.questions == 2


def test_wilson_accepts_a_fractional_count_and_refuses_impossible_ones() -> None:
    # k = 0.5, n = 2, z = 1.96: p = 0.25, scale = 2.9208, centre = (0.25 + 0.9604) / 2.9208,
    # half = 1.96 * sqrt(0.09375 + 0.2401) / 2.9208.
    low, high = wilson(0.5, 2)
    # = 0.41441 -+ 0.38773
    assert (round(low, 4), round(high, 4)) == (0.0267, 0.8021)
    for bad in (5.5, -0.1, float("nan")):
        with pytest.raises(ValueError):
            wilson(bad, 5)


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
    named = [Run(True, rank=1, sentiment="neutral", question=q) for q in "ab"]
    weeks = [
        [*named, *(Run(False, question=q) for q in "cd")],
        [Run(False, question=q) for q in "abcd"],
    ]
    result = rolling(weeks)
    assert result is not None
    # 2 of 8 runs named, rest = (0.20 * 2 + 0.20 * 0.6 * 2) / 8 = 0.08:
    # 100 * (0.35 * 0.25 + 0.08) = 16.75
    assert result.value == 16.75
    # The same 4 questions in both weeks: the band counts 4, not 8.
    assert (result.runs, result.questions) == (8, 4)
    low, high = wilson(1, 4)
    assert (result.low, result.high) == (
        round(100 * (0.35 * low + 0.08), 2),
        round(100 * (0.35 * high + 0.08), 2),
    )
    assert rolling([]) is None


def test_the_rolling_score_uses_at_most_four_weeks() -> None:
    named = [Run(True, rank=1, sentiment="promoted", question="a")]
    missed = [Run(False, question="a")]
    result = rolling([missed, named, named, named, named])  # Oldest first.
    # Named first with a good word, never cited: 100 * (0.35 + 0.20 + 0.20) = 75.
    assert result is not None and result.value == 75 and result.questions == 1


# --- Re-run rule and weekly slices (FR-2.8, Algorithm 4, UT-04) ---------------------------------


def test_a_flipped_answer_is_asked_again() -> None:
    assert needs_rerun(now=True, recent=[False])
    assert needs_rerun(now=False, recent=[True])


def test_an_uncertain_question_is_asked_again() -> None:
    # Rate over this run and the earlier ones: 2 of 4 = 0.5.
    assert needs_rerun(now=True, recent=[True, False, False])


def test_a_stable_question_is_not_asked_again() -> None:
    # The last 8 answers: 1 of 8 = 0.125, and this answer agrees with the last one.
    assert not needs_rerun(now=False, recent=[False] * 8 + [True, False])
    assert not needs_rerun(now=True, recent=[True, True, True, True])


def test_the_rate_rule_alone() -> None:
    """FT-54 without a flip: a rate of 0.5 gets a re-run, a rate of 0.1 does not. A question that
    is truly at 0.1 still gets one in a week where its answer flips (D-044)."""
    assert needs_rerun(now=True, recent=[False, True, True, False, True, False, False, True])
    assert not needs_rerun(now=False, recent=[False] * 9 + [True] + [False] * 3, window=10)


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
    for before, after in ((0.3, 0.3), (0.0, 1.0), (0.5, 1.2)):
        with pytest.raises(ValueError):
            probes_needed(before, after)


def test_a_window_of_one_looks_only_at_this_answer() -> None:
    # The flip rule still applies; the rate is this answer alone, so never 20% to 80%.
    assert not needs_rerun(now=True, recent=[False, True], window=1)
    assert needs_rerun(now=True, recent=[False], window=1)
    with pytest.raises(ValueError):
        needs_rerun(now=True, recent=[True], window=0)
