"""Held-out verdicts (Algorithm 10, BR-36, FR-8.8, FT-91, FT-92, D-070).

Every expected number comes from the hand calculation in `docs/results_hand_calculation.md`.
"""

import random

import pytest
from kyro_api.verdict import Question, algorithm_10, decide, t_quantile

Q = Question

SMALL_CHANGED = [Q(0, 4, 3, 3), Q(1, 4, 3, 3), Q(0, 4, 2, 3)]
SMALL_HELD = [Q(0, 4, 0, 3), Q(1, 4, 1, 3), Q(2, 4, 1, 3), Q(0, 4, 0, 3)]
SRS_CHANGED = [
    Q(1, 3, 3, 3), Q(1, 3, 3, 3), Q(1, 3, 2, 3), Q(0, 3, 2, 3), Q(0, 3, 2, 3),
    Q(0, 3, 1, 3), Q(0, 3, 1, 3), Q(0, 3, 0, 3), Q(0, 3, 0, 3), Q(0, 3, 0, 3),
]  # fmt: skip
SRS_HELD = [Q(1, 3, 2, 3), Q(1, 3, 1, 3), Q(1, 3, 1, 3), Q(0, 3, 1, 3)] + [Q(0, 3, 0, 3)] * 6
SPREAD_CHANGED = [Q(0, 4, 3, 3), Q(0, 4, 3, 3), Q(0, 4, 0, 3), Q(0, 4, 3, 3), Q(4, 4, 1, 3)]
SPREAD_HELD = [Q(0, 4, 0, 3), Q(1, 4, 1, 3), Q(4, 4, 3, 3), Q(0, 4, 0, 3), Q(2, 4, 0, 3)]


def close(value: float | None, expected: float) -> bool:
    return value is not None and abs(value - expected) < 5e-4


def test_fixture_1_small_page_floor_applies() -> None:
    r = decide(SMALL_CHANGED, SMALL_HELD, snapshots=3)
    assert r.verdict == "helped" and r.evidence == "held_out"
    assert close(r.net, 0.82639) and close(r.se, 0.19605)
    assert close(r.low, 0.44214) and close(r.high, 1.21064)
    assert r.df is None  # Algorithm 10's normal band, because it is the wider.
    assert (r.changed.before_named, r.changed.before_total) == (1, 12)
    assert r.held is not None and (r.held.after_named, r.held.after_total) == (2, 12)


def test_fixture_2_srs_fixture_is_helped_with_the_hand_band() -> None:
    """FT-91: 3/30 to 14/30 against 3/30 to 5/30 over 3 snapshots."""
    r = decide(SRS_CHANGED, SRS_HELD, snapshots=3)
    assert (r.changed.before_named, r.changed.after_named, r.changed.after_total) == (3, 14, 30)
    assert r.held is not None and (r.held.before_named, r.held.after_named) == (3, 5)
    assert r.verdict == "helped"
    assert close(r.net, 0.30) and close(r.low, 0.03036) and close(r.high, 0.56964)
    net, low, high = algorithm_10(3, 30, 14, 30, 3, 30, 5, 30)
    assert close(r.low, low) and close(r.high, high) and close(r.net, net)


def test_fixture_2_with_two_changes_at_once_is_unclear() -> None:
    r = decide(SRS_CHANGED, SRS_HELD, snapshots=3, tests=2)
    assert r.verdict == "unclear" and close(r.level, 0.975)
    assert close(r.low, -0.00835) and close(r.high, 0.60835)


@pytest.mark.parametrize("snapshots", [0, 1, 2])
def test_too_early_under_three_snapshots(snapshots: int) -> None:
    """FT-92."""
    for changed, held in ((SRS_CHANGED, SRS_HELD), (SMALL_CHANGED, SMALL_HELD)):
        r = decide(changed, held, snapshots=snapshots)
        assert r.verdict == "too_early" and r.reason == "few_snapshots"
        assert r.net is None and r.low is None and r.high is None


def test_fixture_3_disagreeing_questions_use_the_spread() -> None:
    r = decide(SPREAD_CHANGED, SPREAD_HELD, snapshots=3)
    assert r.verdict == "unclear"
    assert close(r.net, 0.55) and close(r.se, 0.35901)
    assert r.df is not None and abs(r.df - 4.748) < 1e-3
    assert close(r.low, -0.38779) and close(r.high, 1.48779)


def test_fixture_4_before_after_only_is_never_helped() -> None:
    r = decide(SMALL_CHANGED, [], snapshots=3)
    assert r.evidence == "before_after" and r.held is None
    assert r.verdict == "higher_after" and r.df is not None  # Welch band is the wider here.
    assert close(r.low, 0.37463) and close(r.high, 1.23648)


def test_fixture_5_one_question_is_unclear_without_a_band() -> None:
    r = decide([Q(0, 4, 3, 3)], SMALL_HELD, snapshots=3)
    assert r.verdict == "unclear" and r.reason == "few_questions" and r.low is None
    r = decide(SMALL_CHANGED, [Q(0, 4, 0, 3)], snapshots=3)
    assert r.verdict == "unclear" and r.reason == "few_questions"
    r = decide([Q(0, 4, 3, 3)], [], snapshots=3)
    assert r.verdict == "no_visible_change" and r.reason == "few_questions"


def test_a_fall_is_lower() -> None:
    falling = [Q(q.after_named * 4 // 3, 4, q.before_named * 3 // 4, 3) for q in SMALL_CHANGED]
    r = decide(falling, SMALL_HELD, snapshots=3)
    assert r.verdict == "lower" and r.high is not None and r.high < 0


def test_no_movement_at_all_gives_no_band() -> None:
    flat = [Q(0, 4, 0, 3)] * 3
    r = decide(flat, flat, snapshots=4)
    assert r.verdict == "unclear" and r.reason == "no_spread" and r.net == 0


def test_questions_without_answers_on_one_side_are_left_out() -> None:
    r = decide([*SMALL_CHANGED, Q(0, 0, 2, 3), Q(1, 4, 0, 0)], SMALL_HELD, snapshots=3)
    assert r.changed.questions == 3 and close(r.low, 0.44214)


def test_more_tests_never_narrow_the_band() -> None:
    widths = []
    for tests in range(1, 6):
        r = decide(SPREAD_CHANGED, SPREAD_HELD, snapshots=3, tests=tests)
        assert r.low is not None and r.high is not None
        widths.append(r.high - r.low)
    assert widths == sorted(widths)


def test_bad_input_is_refused() -> None:
    with pytest.raises(ValueError):
        Q(5, 4, 0, 3)
    with pytest.raises(ValueError):
        decide(SMALL_CHANGED, SMALL_HELD, snapshots=3, tests=0)


def test_fixture_6_helped_needs_the_page_own_rate_to_rise() -> None:
    changed = [Q(3, 4, 3, 3), Q(2, 4, 0, 3), Q(1, 4, 1, 3), Q(2, 4, 1, 3)]
    held = [Q(4, 4, 0, 3), Q(4, 4, 1, 3)]
    r = decide(changed, held, snapshots=3)
    assert r.low is not None and r.low < 0.001  # Welch, the wider band, nearly crosses zero.
    assert r.verdict == "unclear" and r.reason is None  # The band crosses zero.
    fell_less = [Q(4, 4, 3, 3), Q(4, 4, 3, 3), Q(4, 4, 2, 3)]
    fell_more = [Q(4, 4, 0, 3), Q(4, 4, 0, 3), Q(4, 4, 1, 3)]
    r = decide(fell_less, fell_more, snapshots=3)  # Fixture 6 of the hand calculation.
    assert close(r.net, 0.77778) and close(r.se, 0.15713) and r.df == 4
    assert close(r.low, 0.34150) and close(r.high, 1.21405)
    assert r.verdict == "unclear" and r.reason == "own_rate_opposite"
    r = decide(fell_more, fell_less, snapshots=3)
    assert r.high is not None and r.high < 0 and r.verdict == "lower"


def test_a_few_certain_looking_answers_are_not_helped() -> None:
    """A pooled count of 0 or all is counted as (k + 1) / (n + 2) in the floor."""
    cases = [
        ([Q(0, 3, 2, 9), Q(0, 3, 3, 9)], [Q(0, 3, 0, 9)] * 2),
        ([Q(0, 1, 1, 1)] * 3, [Q(1, 30, 1, 30)] * 3),
        ([Q(0, 1, 1, 1)] * 2, [Q(0, 1, 0, 1), Q(1, 1, 1, 1)]),
    ]
    for changed, held in cases:
        assert decide(changed, held, snapshots=3).verdict == "unclear"


@pytest.mark.parametrize(
    ("p", "df", "expected"),
    [(0.975, 1, 12.706), (0.975, 2, 4.303), (0.975, 5, 2.571), (0.975, 30, 2.042),
     (0.995, 10, 3.169), (0.975, 1e6, 1.960)],
)  # fmt: skip
def test_t_quantile_matches_the_printed_table(p: float, df: float, expected: float) -> None:
    assert abs(t_quantile(p, df) - expected) < 1e-3


def test_the_band_is_the_wider_of_welch_and_algorithm_10() -> None:
    """On random panels the band is never narrower than Algorithm 10's, nor than the Welch band
    of the questions' changes."""
    rng = random.Random(7)  # noqa: S311 - a repeatable test, not a secret
    for _ in range(300):

        def group(n: int) -> list[Question]:
            return [Q(rng.randint(0, 4), 4, rng.randint(0, 3), 3) for _ in range(n)]

        changed, held = group(rng.randint(2, 8)), group(rng.randint(2, 8))
        r = decide(changed, held, snapshots=3)
        if r.low is None or r.high is None:
            continue
        c, h = r.changed, r.held
        assert h is not None
        _, low, high = algorithm_10(
            c.before_named, c.before_total, c.after_named, c.after_total,
            h.before_named, h.before_total, h.after_named, h.after_total,
        )  # fmt: skip
        assert r.high - r.low >= high - low - 1e-9
        dc = [q.change for q in changed if q.counted]
        dh = [q.change for q in held if q.counted]
        vc = sum((x - sum(dc) / len(dc)) ** 2 for x in dc) / (len(dc) - 1) / len(dc)
        vh = sum((x - sum(dh) / len(dh)) ** 2 for x in dh) / (len(dh) - 1) / len(dh)
        parts = [(v, len(d)) for v, d in ((vc, dc), (vh, dh)) if v > 0]
        df = (vc + vh) ** 2 / sum(v**2 / (n - 1) for v, n in parts)
        assert (r.high - r.low) / 2 >= t_quantile(0.975, df) * (vc + vh) ** 0.5 - 1e-9
