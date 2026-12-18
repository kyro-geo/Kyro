"""Share of Voice statistics (FR-3.2, Algorithm 16, D-009, D-055, FT-102)."""

from uuid import UUID, uuid4

import pytest
from kyro_api.measure.score import wilson
from kyro_api.measure.sov import Answer, Share, count, names, standings, trend
from kyro_api.text import fold

N = 50
# The SRS fixture of FR-3.2: weekly shares in percent over 8 weeks, N = 50 answers a week.
FIXTURE = {
    "You": [16, 18, 17, 20, 20, 22, 23, 24],
    "Lahore Tax Advisors": [30, 29, 30, 28, 29, 28, 29, 28],
    "Al-Rehman Financial": [20, 21, 19, 20, 19, 20, 19, 19],
    "Tariq & Associates": [12, 11, 12, 11, 12, 11, 11, 11],
}


def series(name: str) -> list[Share | None]:
    return [Share(percent * N // 100, N, N) for percent in FIXTURE[name]]


def test_one_engine_gives_the_plain_wilson_band() -> None:
    band = Share(12, 50, 50).band
    assert band.value == 0.24
    assert (band.low, band.high) == pytest.approx(wilson(12, 50))
    assert (round(band.low, 3), round(band.high, 3)) == (0.143, 0.374)


def test_one_question_on_four_engines_is_not_four_questions() -> None:
    """D-044 applied to Share of Voice: pooling engines does not narrow the band."""
    pooled = Share(48, 200, 50).band  # 4 engines, 50 questions.
    alone = Share(12, 50, 50).band
    assert pooled.value == alone.value
    assert (pooled.low, pooled.high) == pytest.approx((alone.low, alone.high))


def test_the_fixture_reads_as_the_srs_says_with_noise_labelled() -> None:
    """FT-102: 24%, 8 points up, rank #2 of 4, leader 28%. The two bands of the owner overlap,
    so the 8 points are "within noise" (D-009, Algorithm 16 step 5)."""
    trends = {name: trend(series(name)) for name in FIXTURE}
    you = trends["You"]
    assert you.current == Share(12, 50, 50)
    assert (you.change_points, you.change) == (8, "within_noise")
    assert (trends["Lahore Tax Advisors"].change_points, trends["Tariq & Associates"].change) == (
        -2,
        "within_noise",
    )
    current = {name: t.current for name, t in trends.items() if t.current}
    places = standings(current)
    assert (places["You"].rank, places["You"].of) == (2, 4)
    leader = next(name for name, place in places.items() if place.rank == 1)
    assert (leader, current[leader].band.value) == ("Lahore Tax Advisors", 0.28)
    # 24% and 28% of 50: the bands overlap, so neither the rank nor the lead is called.
    assert places["You"].within_noise and places["Lahore Tax Advisors"].within_noise


def test_a_change_beyond_the_bands_is_called() -> None:
    up = trend([Share(5, 100, 100), None, Share(40, 100, 100)])
    assert (up.change_points, up.change) == (35, "up")
    down = trend([Share(40, 100, 100), Share(5, 100, 100)])
    assert (down.change_points, down.change) == (-35, "down")


def test_fewer_than_two_snapshots_give_no_trend() -> None:
    """FR-3.2: "Trend appears after the second weekly snapshot"."""
    assert trend([None, Share(3, 10, 10)]).change is None
    assert trend([Share(3, 10, 10)]).change_points is None
    assert trend([None, None]).current is None


def test_separate_bands_are_not_within_noise() -> None:
    places = standings({"a": Share(45, 100, 100), "b": Share(5, 100, 100)})
    assert places["a"].rank == 1 and not places["a"].within_noise
    tie = standings({None: Share(5, 10, 10), "x": Share(5, 10, 10)})
    assert tie[None].rank == 1 and tie["x"].within_noise


def test_a_name_counts_as_whole_words_in_any_script() -> None:
    text = fold("Try Smile-Clinic (smileclinic.pk) or ڈینٹل کلینک لاہور.")
    assert names(text, ["Smile Clinic"])
    assert names(text, ["Nope", "smileclinic.pk"])
    assert names(text, ["ڈینٹل کلینک"])
    assert not names(text, ["Smile Clinics"])
    assert not names(text, ["Clinic Lahore Smile"])
    assert not names(text, ["", "  "])


def answer(question: UUID, engine: str, own: bool, text: str) -> Answer:
    return Answer(question, engine, own, fold(text))


def test_counts_pool_engines_and_count_each_answer_once() -> None:
    q1, q2 = uuid4(), uuid4()
    rival = uuid4()
    answers = [
        answer(q1, "chatgpt", True, "Example Dental and Rival Dental, Rival Dental again"),
        answer(q1, "gemini", False, "rival.example is good"),
        answer(q2, "chatgpt", False, "Nobody"),
    ]
    shares = count(answers, {rival: ["Rival Dental", "rival.example"]})
    assert shares[None] == Share(1, 3, 2)
    assert shares[rival] == Share(2, 3, 2)
    assert count([], {rival: ["Rival"]}) == {}
