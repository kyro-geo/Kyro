import pytest
from kyro_api.measure.score import Run, measured_score, prominence, sentiment_value, wilson


def test_wilson_without_data() -> None:
    """UT-01."""
    assert wilson(0, 0) == (0.0, 1.0)


@pytest.mark.parametrize(
    ("k", "n", "low", "high"), [(5, 10, 0.237, 0.763), (0, 10, 0.0, 0.278), (10, 10, 0.722, 1.0)]
)
def test_wilson(k: int, n: int, low: float, high: float) -> None:
    """UT-02."""
    assert wilson(k, n) == pytest.approx((low, high), abs=0.0005)


def test_wilson_refuses_impossible_counts() -> None:
    for k, n in ((3, 2), (-1, 2)):
        with pytest.raises(ValueError, match="between"):
            wilson(k, n)


def test_prominence() -> None:
    """UT-03."""
    assert (prominence(4), prominence(1), prominence(None)) == (0.5, 1.0, 0.0)


def test_sentiment() -> None:
    """UT-04."""
    values = [sentiment_value(s) for s in ("promoted", "neutral", "caveated", "negative", None)]
    assert values == [1, 0.6, 0.3, 0, 0]


@pytest.mark.parametrize(
    ("run", "value"),
    [
        (Run(True, cited=True, rank=1, sentiment="promoted"), 100),
        (Run(False), 0),
    ],
)
def test_score_bounds(run: Run, value: float) -> None:
    """UT-05."""
    score = measured_score([run])
    assert score is not None
    assert score.value == value


def test_the_mention_part_alone_is_worth_35() -> None:
    """UT-05. A very low rank takes the prominence part towards zero."""
    score = measured_score([Run(True, rank=10**12, sentiment="negative")])
    assert score is not None
    assert score.value == 35


def test_a_mixed_week_by_hand() -> None:
    runs = [
        Run(True, cited=True, rank=1, sentiment="promoted"),
        Run(True, rank=4, sentiment="caveated"),
        Run(False, cited=True),
        Run(False),
    ]
    score = measured_score(runs)
    assert score is not None
    # 0.35 * 2/4 + 0.25 * 2/4 + 0.20 * 1.5/4 + 0.20 * 1.3/4 = 0.44
    assert (score.value, score.runs, score.mentions) == (44.0, 4, 2)
    # Wilson for 2 of 4 is 0.1500 to 0.8500, and the other parts add 0.265.
    assert (score.low, score.high) == pytest.approx((31.75, 56.25), abs=0.01)


def test_never_named_is_zero_with_a_band() -> None:
    score = measured_score([Run(False)] * 10)
    assert score is not None
    assert (score.value, score.low) == (0, 0)
    assert score.high == pytest.approx(9.71, abs=0.01)


def test_no_score_without_complete_answers() -> None:
    assert measured_score([]) is None
    assert measured_score([Run(False), Run(True, rank=1)]) is None
    assert measured_score([Run(True, sentiment="neutral")]) is None
