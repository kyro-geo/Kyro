"""Evaluation 9: calibrate the Page Builder quality checks on labelled good and thin pages
(FR-6.7, Algorithm 13, FT-70, W-08, D-102).

Usage: uv run python eval/harness.py page_builder

Each labelled batch is rendered with its template, exactly as the checks see it before any
credit is used (no opening yet). The three measures are computed once per page with the real
embedding model; the thresholds are then chosen by a grid search for the highest balanced
accuracy (thin pages flagged, good pages not), and checked by leaving one batch out at a time:
the thresholds are chosen on the other batches and scored on the one left out. Calls no paid API.
"""

import json
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from kyro_api.crawler.embed import Embedder
from kyro_api.page_builder import quality
from kyro_api.page_builder import rows as data
from kyro_api.page_builder.template import Body

HERE = Path(__file__).parent
LABELS = HERE / "labels" / "page_builder.json"
START = quality.Thresholds(similarity_max=0.85, unique_share_min=0.18, facts_min=3)
SIMILARITY = [round(0.70 + 0.01 * i, 2) for i in range(30)]  # 0.70 to 0.99
UNIQUE = [round(0.02 * i, 2) for i in range(26)]  # 0.00 to 0.50
FACTS = [1, 2, 3, 4, 5]


@dataclass(frozen=True)
class Measured:
    batch: str
    value: str
    label: str  # "good" or "thin"
    similarity: float
    unique_share: float
    facts: int

    def flags(self, limits: quality.Thresholds) -> list[str]:
        found = []
        if self.similarity > limits.similarity_max:
            found.append("similar")
        if self.unique_share < limits.unique_share_min:
            found.append("low_unique_share")
        if self.facts < limits.facts_min:
            found.append("few_facts")
        return found


def measure(
    labels: dict[str, Any], embed: Embedder, *, variable: bool
) -> tuple[list[Measured], int]:
    """Every page that passes row validation, and how many rows validation rejected. With
    `variable`, similarity compares only the text that changes from page to page."""
    found: list[Measured] = []
    rejected = 0
    for batch in labels["batches"]:
        body = Body.model_validate(batch["template"])
        variables = batch["variables"]
        rows = [data.Row(values=r["values"], facts=r["facts"]) for r in batch["rows"]]
        data.validate(rows, variables, location=False)
        kept = [(row, raw) for row, raw in zip(rows, batch["rows"], strict=True)
                if row.validation == "ok"]  # fmt: skip
        rejected += len(rows) - len(kept)
        inputs = [quality.PageInput(row.values, row.facts) for row, _ in kept]
        texts = [quality.page_text(body, batch["brand"], page) for page in inputs]
        fixed = quality.fixed_words(body, batch["brand"], variables)
        compare = [quality.variable_text(page) for page in inputs] if variable else None
        counts = [len(p.facts) for p in inputs]
        results = quality.check(texts, counts, fixed, embed, START, compare)
        found += [
            Measured(batch["id"], " ".join(raw["values"].values()), raw["label"],
                     result.similarity, result.unique_share, result.facts)
            for (_, raw), result in zip(kept, results, strict=True)
        ]  # fmt: skip
    return found, rejected


@dataclass(frozen=True)
class Score:
    accuracy: float
    balanced: float
    thin_caught: float  # Recall of "thin".
    good_flagged: float  # False alarms on good pages.
    pages: int


def score(pages: Sequence[Measured], limits: quality.Thresholds,
          flagged: Callable[[Measured], bool] | None = None) -> Score:  # fmt: skip
    test = flagged or (lambda page: bool(page.flags(limits)))
    thin = [p for p in pages if p.label == "thin"]
    good = [p for p in pages if p.label == "good"]
    caught = sum(test(p) for p in thin) / len(thin) if thin else 0.0
    false = sum(test(p) for p in good) / len(good) if good else 0.0
    right = sum(test(p) == (p.label == "thin") for p in pages)
    return Score(right / len(pages), (caught + 1 - false) / 2, caught, false, len(pages))


def _distance(limits: quality.Thresholds) -> float:
    """From the starting values, scaled to each grid: ties go to the smallest change."""
    return (abs(limits.similarity_max - START.similarity_max) / 0.30
            + abs(limits.unique_share_min - START.unique_share_min) / 0.50
            + abs(limits.facts_min - START.facts_min) / 4)  # fmt: skip


def grid() -> Iterable[quality.Thresholds]:
    for s in SIMILARITY:
        for u in UNIQUE:
            for f in FACTS:
                yield quality.Thresholds(s, u, f)


def calibrate(pages: Sequence[Measured]) -> quality.Thresholds:
    return max(grid(), key=lambda t: (round(score(pages, t).balanced, 9), -_distance(t)))


def leave_one_batch_out(pages: Sequence[Measured]) -> tuple[Score, list[str]]:
    lines = []
    guesses: list[tuple[Measured, bool]] = []
    for batch in sorted({p.batch for p in pages}):
        train = [p for p in pages if p.batch != batch]
        test = [p for p in pages if p.batch == batch]
        chosen = calibrate(train)
        held = score(test, chosen)
        guesses += [(p, bool(p.flags(chosen))) for p in test]
        lines.append(f"| {batch} | {chosen.similarity_max:.2f} | {chosen.unique_share_min:.2f} | "
                     f"{chosen.facts_min} | {held.accuracy:.3f} |")  # fmt: skip
    decided = dict((id(p), g) for p, g in guesses)
    overall = score(pages, START, flagged=lambda p: decided[id(p)])
    return overall, lines


@dataclass(frozen=True)
class Variant:
    name: str
    pages: list[Measured]
    start: Score
    chosen: quality.Thresholds
    best: Score
    held: Score
    folds: list[str]


def variant(name: str, pages: list[Measured]) -> Variant:
    chosen = calibrate(pages)
    held, folds = leave_one_batch_out(pages)
    return Variant(name, pages, score(pages, START), chosen, score(pages, chosen), held, folds)


def _row(name: str, s: Score) -> str:
    return (f"| {name} | {s.accuracy:.3f} | {s.balanced:.3f} | {s.thin_caught:.3f} | "
            f"{s.good_flagged:.3f} |")  # fmt: skip


def report(whole: Variant, varying: Variant, rejected: int) -> tuple[list[str], Variant]:
    """The variant with the better held-out balanced accuracy is chosen; the SRS's own method
    (similarity of whole pages) wins a tie."""
    pick = varying if varying.held.balanced > whole.held.balanced else whole
    # The starting values were fixed before these labels existed, so their score here is already
    # a held-out score. A grid choice replaces them only if it does better when the batch it is
    # scored on was left out of its choice.
    fitted = pick.held.balanced > pick.start.balanced
    chosen = pick.chosen if fitted else START
    pages, best = pick.pages, score(pick.pages, chosen)
    held = pick.held if fitted else pick.start
    thin = sum(p.label == "thin" for p in pages)
    head = "| Thresholds | Accuracy | Balanced accuracy | Thin pages flagged | Good pages flagged |"
    rule = "|---|---|---|---|---|"
    verdict = (
        "the grid search's thresholds, which beat the starting values on held-out batches"
        if fitted
        else "the starting values: the grid search's thresholds did worse on held-out batches "
        f"(balanced accuracy {pick.held.balanced:.3f} against {pick.start.balanced:.3f})"
    )
    lines = [
        f"**Calibrated.** {len(pages)} labelled pages in {len({p.batch for p in pages})} batches "
        f"({thin} thin, {len(pages) - thin} good; {rejected} more rows were rejected by row "
        f"validation and never reach the checks). Similarity is measured on {pick.name}. Kept: "
        f"{verdict}. Thresholds: similarity above {chosen.similarity_max:.2f}, unique share below "
        f"{chosen.unique_share_min:.2f}, fewer than {chosen.facts_min} facts. Held-out accuracy "
        f"{held.accuracy:.3f} (balanced {held.balanced:.3f}), thin pages flagged "
        f"{held.thin_caught:.3f}, good pages flagged {held.good_flagged:.3f}. The same values on "
        f"whole pages gave {whole.start.accuracy:.3f}.",
        "",
        "One labeller and fictional businesses: re-calibrate on pilot sites (Q-009). The pages "
        "are scored as the checks see them before any credit is used, without the opening the "
        "model writes later. The held-out figure is the honest one: the all-pages figure is "
        "measured on the pages the thresholds were chosen on.",
        "",
        "Two ways to measure similarity:",
        "",
        head,
        rule,
    ]
    for v in (whole, varying):
        lines += [
            _row(f"{v.name}: start ({START.similarity_max}, {START.unique_share_min}, "
                 f"{START.facts_min})", v.start),
            _row(f"{v.name}: chosen ({v.chosen.similarity_max}, {v.chosen.unique_share_min}, "
                 f"{v.chosen.facts_min}), all pages", v.best),
            _row(f"{v.name}: chosen on the other batches (leave one batch out)", v.held),
        ]  # fmt: skip
    lines += [
        "",
        f"Each check alone, at the kept values ({pick.name}):",
        "",
        head.replace("Thresholds", "Check"),
        rule,
        _row("Similarity", score(pages, chosen, lambda p: p.similarity > chosen.similarity_max)),
        _row("Unique share",
             score(pages, chosen, lambda p: p.unique_share < chosen.unique_share_min)),
        _row("Unique facts", score(pages, chosen, lambda p: p.facts < chosen.facts_min)),
        "",
        "What the grid search chose with each batch left out:",
        "",
        "| Batch left out | Similarity | Unique share | Facts | Accuracy on it |",
        "|---|---|---|---|---|",
        *pick.folds,
        "",
        "Every page:",
        "",
        "| Batch | Value | Label | Similarity | Unique share | Facts | Flags (kept values) |",
        "|---|---|---|---|---|---|---|",
    ]  # fmt: skip
    lines += [
        f"| {p.batch} | {p.value} | {p.label} | {p.similarity:.3f} | {p.unique_share:.3f} | "
        f"{p.facts} | {', '.join(p.flags(chosen)) or 'none'} |"
        for p in pages
    ]
    return lines, Variant(pick.name, pages, pick.start, chosen, best, held, pick.folds)


WHOLE = "whole pages"
VARYING = "the text that changes per page"


def run(embed: Embedder) -> tuple[list[str], Variant]:
    labels = json.loads(LABELS.read_text(encoding="utf-8"))
    whole, rejected = measure(labels, embed, variable=False)
    varying, _ = measure(labels, embed, variable=True)
    return report(variant(WHOLE, whole), variant(VARYING, varying), rejected)
