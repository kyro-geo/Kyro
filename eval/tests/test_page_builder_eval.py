"""Evaluation 9's scoring and calibration, by hand, without the embedding model."""

import json

from page_builder import LABELS, START, Measured, calibrate, leave_one_batch_out, score


def page(batch: str, label: str, similarity: float, share: float, facts: int) -> Measured:
    return Measured(batch, "x", label, similarity, share, facts)


PAGES = [
    page("a", "good", 0.40, 0.40, 4), page("a", "thin", 0.95, 0.40, 4),
    page("a", "thin", 0.40, 0.05, 4), page("a", "thin", 0.40, 0.40, 1),
    page("b", "good", 0.50, 0.30, 3), page("b", "thin", 0.90, 0.30, 3),
]  # fmt: skip


def test_scores_by_hand() -> None:
    """At the starting values every thin page is flagged and no good page is."""
    found = score(PAGES, START)
    assert (found.accuracy, found.thin_caught, found.good_flagged) == (1.0, 1.0, 0.0)
    loose = START.__class__(0.99, 0.0, 1)  # Flags nothing.
    nothing = score(PAGES, loose)
    assert (nothing.accuracy, nothing.balanced) == (2 / 6, 0.5)


def test_calibration_prefers_the_smallest_change_on_a_tie() -> None:
    assert calibrate(PAGES) == START
    held, folds = leave_one_batch_out(PAGES)
    assert len(folds) == 2 and held.pages == 6


def test_the_labelled_set_is_complete() -> None:
    """At least 40 pages in 5 batches, both labels in every batch, a reason for each."""
    data = json.loads(LABELS.read_text(encoding="utf-8"))
    rows = [row for batch in data["batches"] for row in batch["rows"]]
    assert len(rows) >= 40 and len(data["batches"]) >= 5
    for batch in data["batches"]:
        assert {r["label"] for r in batch["rows"]} == {"good", "thin"}
    assert all(r["why"] for r in rows)
