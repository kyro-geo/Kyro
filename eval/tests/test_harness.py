"""The evaluation harness: hand-checked metrics, and no result without labels."""

from pathlib import Path

import pytest
from harness import (
    AppComparison,
    ClaimLabel,
    ClaimPrediction,
    Parsed,
    ParseLabel,
    ParsePrediction,
    RepeatPair,
    accuracy_report,
    api_gap_report,
    cohen_kappa,
    load,
    macro_f1,
    parse_report,
    precision_recall,
    repeatability_report,
)


def test_kappa_by_hand() -> None:
    # 10 items: both "yes" 4, both "no" 4, split 2. Observed 0.8.
    # Each labeller says "yes" 5 times: expected 0.5 * 0.5 + 0.5 * 0.5 = 0.5. Kappa 0.3 / 0.5.
    a = ["yes"] * 5 + ["no"] * 5
    b = ["yes"] * 4 + ["no"] + ["yes"] + ["no"] * 4
    assert cohen_kappa(a, b) == pytest.approx(0.6)
    assert cohen_kappa([], []) is None
    assert cohen_kappa(["yes"] * 3, ["yes"] * 3) is None  # Chance agreement is already 1.


def test_macro_f1_and_precision_by_hand() -> None:
    truth = ["a", "a", "b", "b"]
    guess = ["a", "b", "b", "b"]
    # a: tp 1, fp 0, fn 1, F1 2/3. b: tp 2, fp 1, fn 0, F1 4/5. Mean 11/15.
    assert macro_f1(truth, guess) == pytest.approx(11 / 15)
    # Guessed "b" 3 times, right 2: precision 2/3. True "b" 2 times, both found: recall 1.
    assert precision_recall(truth, guess, "b") == (pytest.approx(2 / 3), 1.0)
    assert precision_recall(truth, guess, "c") == (None, None)


def label(n: int, mentioned: bool, rank: int | None = None, tone: str = "absent") -> ParseLabel:
    return ParseLabel.model_validate(
        {
            "id": str(n),
            "labeller": "AB",
            "label": Parsed(mentioned=mentioned, rank=rank, sentiment=tone),
        }  # type: ignore[arg-type]
    )


def guess(
    n: int, mentioned: bool, rank: int | None = None, tone: str = "absent"
) -> ParsePrediction:
    return ParsePrediction(
        id=str(n), predicted=Parsed(mentioned=mentioned, rank=rank, sentiment=tone)
    )  # type: ignore[arg-type]


def test_no_parsing_result_below_100_labels() -> None:
    report = parse_report(
        [label(n, False) for n in range(99)], [guess(n, False) for n in range(99)]
    )
    assert report.lines == [
        "**Not run.** It needs 100 hand-labelled answers with the parser's output; "
        "99 labelled so far."
    ]


def test_parsing_report_by_hand() -> None:
    # 100 answers: 90 named at rank 1 and read so; 5 named but missed; 5 absent and read so.
    labels = [label(n, True, 1, "neutral") for n in range(95)] + [
        label(n, False) for n in range(95, 100)
    ]
    guesses = [guess(n, True, 1, "neutral") for n in range(90)] + [
        guess(n, False) for n in range(90, 100)
    ]
    text = parse_report(labels, guesses).text()
    assert "Mention accuracy: 0.950 (target 0.95 or more: met)" in text
    assert "Rank accuracy, where both say the brand is named: 1.000 over 90 answers" in text
    # neutral: tp 90, fn 5, F1 180/185. absent: tp 5, fp 5, F1 10/15. Mean 0.8198.
    assert "Sentiment macro-F1: 0.820" in text


def test_accuracy_needs_two_labellers() -> None:
    labels = [ClaimLabel(id=str(n), labeller="AB", verdict="supported") for n in range(60)]
    predictions = [ClaimPrediction(id=str(n), verdict="supported") for n in range(60)]
    assert "Not run" in accuracy_report(labels, predictions).text()


def test_accuracy_report_by_hand() -> None:
    labels = []
    for n in range(50):
        verdict = "contradicted" if n < 10 else "supported"
        labels.append(ClaimLabel(id=str(n), labeller="AB", verdict=verdict))
        labels.append(ClaimLabel(id=str(n), labeller="CD", verdict=verdict))
    # The system flags 8 of the 10 contradicted claims and 2 supported ones.
    predictions = [
        ClaimPrediction(
            id=str(n), verdict="contradicted" if n < 8 or n in (20, 21) else "supported"
        )
        for n in range(50)
    ]
    text = accuracy_report(labels, predictions).text()
    assert 'Precision of "contradicted": 0.800' in text
    assert 'Recall of "contradicted": 0.800' in text
    assert "Cohen's kappa between the two labellers: 1.000" in text


def test_reruns_are_left_out_of_repeatability() -> None:
    planned = [
        RepeatPair(question_id=str(n), engine="gemini", week="2026-12-14", first=n < 20,
                   second=n < 18 or n == 29, planned=True)
        for n in range(30)
    ]  # fmt: skip
    reruns = [
        RepeatPair(question_id="x", engine="gemini", week="2026-12-14", first=True,
                   second=False, planned=False)
    ]  # fmt: skip
    text = repeatability_report(planned + reruns).text()
    # Disagree on n = 18, 19 and 29: 27 of 30.
    assert "Same answer twice: 0.900" in text
    assert "1 re-run pairs are left out" in text
    assert "Not run" in repeatability_report(planned[:29] + reruns * 5).text()


def test_api_gap_by_hand() -> None:
    rows = [
        AppComparison(question=f"q{n}", engine="chatgpt", day="2026-12-21", api_mentioned=n < 10,
                      app_mentioned=n < 7, labeller="AB")
        for n in range(30)
    ]  # fmt: skip
    text = api_gap_report(rows).text()
    assert "Same mention result in both: 0.900" in text
    assert "chatgpt: named in the API 10 times, in the app 7 times, of 30." in text


def test_a_bad_label_stops_the_run(tmp_path: Path) -> None:
    path = tmp_path / "parse.jsonl"
    path.write_text('{"id": "1", "labeller": "AB", "label": {"mentioned": "maybe"}}\n', "utf-8")
    with pytest.raises(SystemExit, match=r"parse\.jsonl:1"):
        load(path, ParseLabel)
    assert load(tmp_path / "missing.jsonl", ParseLabel) == []


def test_factguard_set_meets_its_targets() -> None:
    """Evaluation 3 runs in CI: the guard is code, so no paid API is needed (D-060)."""
    from harness import HERE, factguard_report, load_guard_set, run_guard

    outcomes = run_guard(load_guard_set(HERE / "labels" / "factguard.json"))
    report = factguard_report(outcomes)
    assert report.lines[0].startswith("**Targets met.**"), report.lines[0]
    assert sum(bool(o.case.planted) for o in outcomes) >= 40


def test_factguard_report_needs_enough_cases() -> None:
    from harness import factguard_report

    assert factguard_report([]).lines[0].startswith("**Not run.**")


def test_jsonld_set_meets_its_target() -> None:  # Evaluation 6, FT-38
    from harness import jsonld_report, load_jsonld_set, run_jsonld

    labels = Path(__file__).parent.parent / "labels" / "jsonld.json"
    report = jsonld_report(run_jsonld(load_jsonld_set(labels).pages))
    assert report.lines[0].startswith("**Target met.**"), report.lines[0]


def test_jsonld_report_needs_enough_blocks() -> None:
    from harness import jsonld_report

    assert "Not run" in jsonld_report([("p", "Organization", [], True)]).lines[0]


def test_articles_keep_planted_facts_out() -> None:
    """Evaluation 3 on articles: the catch rate holds, and no planted number, quotation, name or
    link reaches the owner (the two known misses carry none of them)."""
    from harness import (
        CATCH_TARGET,
        HERE,
        article_cases,
        load_article_set,
        load_guard_set,
        run_articles,
    )

    data = load_guard_set(HERE / "labels" / "factguard.json")
    extra = load_article_set(HERE / "labels" / "factguard_articles.json").cases
    outcomes = run_articles(data, article_cases(data, extra))
    planted = [o for o in outcomes if o.case.planted]
    caught = [o for o in planted if not o.survived]
    assert len(caught) / len(planted) >= CATCH_TARGET
    assert {o.case.id for o in planted if o.survived} <= {"art-agency-04", "art-clinic-10"}
