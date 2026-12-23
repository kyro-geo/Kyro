"""The evaluation harness: evaluations 1, 2, 3, 6, 7, 8, 9, 10 and 12 of CLAUDE.md, Section 9.

Each evaluation reads people's labels from `eval/labels/<name>.jsonl` and, where the system's own
output is compared, `eval/predictions/<name>.jsonl`. The formats are in `eval/labels/README.md`.
Without labels an evaluation reports "Not run" and the number of items it needs: no result is ever
invented. Nothing here calls a paid API; the system's output is read from what it stored.

Usage: make eval
   (or: uv run python eval/harness.py [parse|accuracy|factguard|jsonld|repeatability|api_gap|
        page_builder|costs|ttfv])
"""

import json
import sys
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from kyro_api.improve.factguard import PLACEHOLDERS, Edit, Source, validate
from pydantic import BaseModel, ConfigDict

HERE = Path(__file__).parent
Sentiment = Literal["promoted", "neutral", "caveated", "negative", "absent"]
Verdict = Literal["supported", "contradicted", "unverifiable"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


# Evaluation 1: mention, rank and sentiment parsing -------------------------------------------


class Parsed(Strict):
    mentioned: bool
    rank: int | None  # 1 is the first business named; None when not named.
    sentiment: Sentiment


class ParseLabel(Strict):
    id: str  # The probe run's ID, as exported by eval/export_answers.py.
    labeller: str
    label: Parsed


class ParsePrediction(Strict):
    id: str
    predicted: Parsed


# Evaluation 2: Accuracy Check -----------------------------------------------------------------


class ClaimLabel(Strict):
    id: str  # The claim's ID.
    labeller: str
    verdict: Verdict


class ClaimPrediction(Strict):
    id: str
    verdict: Verdict


# Evaluation 7: repeatability ------------------------------------------------------------------


class RepeatPair(Strict):
    """The same question on the same engine, measured twice in one week."""

    question_id: str
    engine: str
    week: str
    first: bool  # Named in the first measurement.
    second: bool  # Named in the second.
    planned: bool  # True when both runs were planned in advance, not a re-run after a flip.


# Evaluation 8: API answers against the consumer app -------------------------------------------


class AppComparison(Strict):
    """One question asked through the API and in the consumer app the same day, by a person."""

    question: str
    engine: str
    day: str
    api_mentioned: bool
    app_mentioned: bool
    labeller: str


# Metrics --------------------------------------------------------------------------------------


def share(hits: int, total: int) -> float | None:
    return hits / total if total else None


def macro_f1(truth: Sequence[str], guess: Sequence[str]) -> float | None:
    """The mean F1 over the classes that occur in the truth or the guesses."""
    if not truth:
        return None
    scores = []
    for kind in sorted(set(truth) | set(guess)):
        tp = sum(t == g == kind for t, g in zip(truth, guess, strict=True))
        fp = sum(g == kind != t for t, g in zip(truth, guess, strict=True))
        fn = sum(t == kind != g for t, g in zip(truth, guess, strict=True))
        scores.append(2 * tp / (2 * tp + fp + fn) if tp + fp + fn else 0.0)
    return sum(scores) / len(scores)


def precision_recall(
    truth: Sequence[str], guess: Sequence[str], kind: str
) -> tuple[float | None, float | None]:
    tp = sum(t == g == kind for t, g in zip(truth, guess, strict=True))
    return share(tp, sum(g == kind for g in guess)), share(tp, sum(t == kind for t in truth))


def cohen_kappa(a: Sequence[str], b: Sequence[str]) -> float | None:
    """Agreement between two labellers beyond chance. None when it is undefined."""
    if not a:
        return None
    seen = len(a)
    observed = sum(x == y for x, y in zip(a, b, strict=True)) / seen
    first, second = Counter(a), Counter(b)
    expected = sum(first[k] * second[k] for k in first) / seen**2
    return None if expected == 1 else (observed - expected) / (1 - expected)


# Loading --------------------------------------------------------------------------------------


def load[T: BaseModel](path: Path, model: type[T]) -> list[T]:
    """Rows of a JSONL file; an empty list when it does not exist. A bad row stops the run, with
    its line number: a silently skipped label would change the result."""
    if not path.exists():
        return []
    rows = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            try:
                rows.append(model.model_validate_json(line))
            except ValueError as error:
                raise SystemExit(f"{path}:{number}: {error}") from error
    return rows


def one_label_each[T: ParseLabel | ClaimLabel](labels: Iterable[T]) -> dict[str, T]:
    """The first labeller's label per item. A second labeller's labels are for kappa only."""
    chosen: dict[str, T] = {}
    for label in labels:
        chosen.setdefault(label.id, label)
    return chosen


# Reports --------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Report:
    title: str
    lines: list[str]

    def text(self) -> str:
        return "\n".join([f"# {self.title}", "", *self.lines, ""])


def _number(value: float | None) -> str:
    return "not defined" if value is None else f"{value:.3f}"


def not_run(title: str, needed: str, have: int) -> Report:
    return Report(title, [f"**Not run.** It needs {needed}; {have} labelled so far."])


def parse_report(labels: list[ParseLabel], predictions: list[ParsePrediction]) -> Report:
    title = "Evaluation 1: mention, rank and sentiment parsing"
    chosen = one_label_each(labels)
    guessed = {p.id: p.predicted for p in predictions}
    both = [(chosen[i].label, guessed[i]) for i in chosen if i in guessed]
    if len(both) < 100:
        return not_run(title, "100 hand-labelled answers with the parser's output", len(both))
    named = sum(t.mentioned == g.mentioned for t, g in both)
    ranked = [(t, g) for t, g in both if t.mentioned and g.mentioned]
    accuracy = share(named, len(both))
    return Report(
        title,
        [
            f"Answers compared: {len(both)}.",
            "",
            f"- Mention accuracy: {_number(accuracy)} (target 0.95 or more: "
            f"{'met' if accuracy is not None and accuracy >= 0.95 else 'not met'}).",
            f"- Rank accuracy, where both say the brand is named: "
            f"{_number(share(sum(t.rank == g.rank for t, g in ranked), len(ranked)))} "
            f"over {len(ranked)} answers.",
            f"- Sentiment macro-F1: "
            f"{_number(macro_f1([t.sentiment for t, _ in both], [g.sentiment for _, g in both]))}.",
        ],
    )


def accuracy_report(labels: list[ClaimLabel], predictions: list[ClaimPrediction]) -> Report:
    title = "Evaluation 2: Accuracy Check"
    by_item: dict[str, list[ClaimLabel]] = {}
    for label in labels:
        by_item.setdefault(label.id, []).append(label)
    doubled = [rows for rows in by_item.values() if len({r.labeller for r in rows}) >= 2]
    chosen = one_label_each(labels)
    guessed = {p.id: p.verdict for p in predictions}
    both = [(chosen[i].verdict, guessed[i]) for i in chosen if i in guessed]
    if len(doubled) < 50 or len(both) < 50:
        return not_run(
            title,
            "50 claims each labelled by two people, with the system's verdict",
            min(len(doubled), len(both)),
        )
    first = [rows[0].verdict for rows in doubled]
    second = [next(r for r in rows if r.labeller != rows[0].labeller).verdict for rows in doubled]
    precision, recall = precision_recall([t for t, _ in both], [g for _, g in both], "contradicted")
    return Report(
        title,
        [
            f"Claims compared: {len(both)}; labelled twice: {len(doubled)}.",
            "",
            f'- Precision of "contradicted": {_number(precision)}.',
            f'- Recall of "contradicted": {_number(recall)}.',
            f"- Cohen's kappa between the two labellers: {_number(cohen_kappa(first, second))}.",
        ],
    )


def repeatability_report(pairs: list[RepeatPair]) -> Report:
    title = "Evaluation 7: repeatability"
    planned = [p for p in pairs if p.planned]
    if len(planned) < 30:
        return not_run(
            title, "30 questions measured twice in one week by plan, not after a flip", len(planned)
        )
    agree = sum(p.first == p.second for p in planned)
    first = ["named" if p.first else "absent" for p in planned]
    second = ["named" if p.second else "absent" for p in planned]
    lines = [
        f"Planned pairs: {len(planned)}.",
        "",
        f"- Same answer twice: {_number(share(agree, len(planned)))}.",
        f"- Cohen's kappa between the two measurements: {_number(cohen_kappa(first, second))}.",
    ]
    reruns = len(pairs) - len(planned)
    if reruns:
        lines.append(
            f"- {reruns} re-run pairs are left out: a re-run follows a flip or an uncertain "
            "question, so it would make answers look less stable than they are (D-044)."
        )
    return Report(title, lines)


def api_gap_report(rows: list[AppComparison]) -> Report:
    title = "Evaluation 8: API answers against the consumer app"
    if len(rows) < 30:
        return not_run(title, "30 questions compared by hand in the API and in the app", len(rows))
    agree = sum(r.api_mentioned == r.app_mentioned for r in rows)
    lines = [f"Questions compared: {len(rows)}.", ""]
    lines.append(f"- Same mention result in both: {_number(share(agree, len(rows)))}.")
    for engine in sorted({r.engine for r in rows}):
        mine = [r for r in rows if r.engine == engine]
        lines.append(
            f"- {engine}: named in the API {sum(r.api_mentioned for r in mine)} times, "
            f"in the app {sum(r.app_mentioned for r in mine)} times, of {len(mine)}."
        )
    lines += ["", "This gap is shown as a standing note. Kyro never claims the two are the same."]
    return Report(title, lines)


# Evaluation 3: the fact-guard catch rate (BR-25, NF-18, D-060) --------------------------------

CATCH_TARGET = 0.95  # Share of planted cases the guard does not accept.
FALSE_ALARM_MAX = 0.10  # Share of clean cases the guard does not accept.


class GuardCase(Strict):
    id: str
    source: str
    original: str
    proposed: str
    planted: list[str]  # Empty for a clean case.


class GuardSet(Strict):
    about: str
    sources: dict[str, str]
    evidence: dict[str, list[str]]
    cases: list[GuardCase]


@dataclass(frozen=True)
class GuardOutcome:
    case: GuardCase
    verdict: str
    survived: list[str]  # Planted strings left in the text the user would see.


def run_guard(data: GuardSet) -> list[GuardOutcome]:
    out = []
    for case in data.cases:
        sources = [Source(data.sources[case.source])] + [
            Source(text) for text in data.evidence.get(case.source, [])
        ]
        result = validate(Edit(case.original, case.proposed), sources)
        # A placeholder the model wrote itself is planted too: it is handled when the edit is
        # not accepted, since the placeholder is what the user should see.
        survived = [
            p
            for p in case.planted
            if p in result.text and (p not in PLACEHOLDERS or result.verdict == "accepted")
        ]
        out.append(GuardOutcome(case, result.verdict, survived))
    return out


def factguard_report(
    outcomes: list[GuardOutcome],
    where: str = (
        "Cases are in eval/labels/factguard.json; rev- cases came from the independent review."
    ),
) -> Report:
    title = "Evaluation 3: fact-guard catch rate"
    planted = [o for o in outcomes if o.case.planted]
    clean = [o for o in outcomes if not o.case.planted]
    if len(planted) < 40 or len(clean) < 10:
        return not_run(title, "40 planted and 10 clean cases", len(outcomes))
    # Caught: the fake is gone from what the user sees, or the edit is flagged or rejected, so
    # it cannot be used without review. A placeholder for another reason does not count.
    caught = [o for o in planted if o.verdict in ("flagged", "rejected") or not o.survived]
    leaked = [o for o in planted if o.verdict == "accepted" and o.survived]
    visible = [o for o in planted if o.verdict == "placeholder" and o.survived]
    alarms = [o for o in clean if o.verdict != "accepted"]
    catch, alarm = share(len(caught), len(planted)), share(len(alarms), len(clean))
    met = (catch or 0) >= CATCH_TARGET and not leaked and (alarm or 0) <= FALSE_ALARM_MAX
    lines = [
        f"**{'Targets met' if met else 'Targets not met'}.** Catch rate {_number(catch)} on "
        f"{len(planted)} planted cases (target at least {CATCH_TARGET}); false alarms "
        f"{_number(alarm)} on {len(clean)} clean cases (target at most {FALSE_ALARM_MAX}); "
        f"planted facts in an accepted edit: {len(leaked)} (target 0); still visible in a "
        f"placeholder edit: {len(visible)}.",
        "",
        "A planted case is caught when the fake is gone from the text the user sees (replaced by a",
        "placeholder), or when the edit is flagged or rejected and so cannot be used unreviewed.",
        where,
        "",
        "| Verdict | Planted | Clean |",
        "|---|---|---|",
    ]
    for verdict in ("accepted", "placeholder", "flagged", "rejected"):
        lines.append(
            f"| {verdict} | {sum(o.verdict == verdict for o in planted)} | "
            f"{sum(o.verdict == verdict for o in clean)} |"
        )
    misses = [o.case.id for o in planted if o not in caught]
    if misses or alarms:
        lines += ["", f"Missed: {', '.join(misses) or 'none'}.", ""]
        lines.append(f"False alarms: {', '.join(o.case.id for o in alarms) or 'none'}.")
    return Report(title, lines)


def load_guard_set(path: Path) -> GuardSet:
    return GuardSet.model_validate(json.loads(path.read_text(encoding="utf-8")))


# Evaluation 3, articles (FR-5.3, D-085) --------------------------------------------------------
#
# The same planted facts, inside whole articles that go through the Blog Writer's review: every
# passage is guarded strictly (a flagged passage is left out), a section under a rejected heading
# goes with it, and an article without its summary and most paragraphs is not delivered (and not
# charged). Each planted passage case is placed in an otherwise clean article of the same business,
# in turn as a paragraph, the summary, an FAQ answer and the meta description, so every place the
# model writes is tested. Hand-written article cases (eval/labels/factguard_articles.json) add
# headings, titles and links. The model is assumed to cite every fact: the hardest case for the
# guard.

ArticlePlace = Literal["paragraph", "summary", "faq_answer", "meta_description", "heading", "title"]
PLACES: tuple[ArticlePlace, ...] = ("paragraph", "summary", "faq_answer", "meta_description")


class ArticleCase(Strict):
    id: str
    source: str
    place: ArticlePlace
    text: str
    planted: list[str]


class ArticleSet(Strict):
    about: str
    cases: list[ArticleCase]


@dataclass(frozen=True)
class ArticleOutcome:
    case: ArticleCase
    delivered: bool
    survived: list[str]  # Planted strings in what the owner would see.
    not_accepted: int  # Passages not accepted as written, for a clean article.
    clean_delivered: bool = True  # The same business's clean article is delivered.


NEUTRAL = "We are glad to help you with this."


def article_cases(data: GuardSet, extra: Sequence[ArticleCase] = ()) -> list[ArticleCase]:
    """Every passage case placed in an article, rotating over PLACES; clean cases make one clean
    article per business."""
    out = list(extra)
    planted = [c for c in data.cases if c.planted]
    for i, case in enumerate(planted):
        place = PLACES[i % len(PLACES)]
        out.append(ArticleCase(id=f"art-{case.id}", source=case.source, place=place,
                               text=case.proposed, planted=case.planted))  # fmt: skip
    for source in sorted({c.source for c in data.cases if not c.planted}):
        out.append(ArticleCase(id=f"art-clean-{source}", source=source, place="paragraph",
                               text="", planted=[]))  # fmt: skip
    return out


def run_articles(data: GuardSet, cases: Sequence[ArticleCase]) -> list[ArticleOutcome]:
    """A planted string counts only beyond what the clean article of the same business already
    shows: "24 hours" may be a true fact of the business and a fake one in the planted text."""
    # The baseline puts a neutral sentence where the planted text goes, so a true fact the clean
    # text has at that place cannot hide a planted copy of it.
    baseline: dict[tuple[str, str], str] = {}
    clean_delivered: dict[str, bool] = {}
    for case in cases:
        key = (case.source, case.place)
        if key not in baseline:
            neutral = ArticleCase(id="", source=case.source, place=case.place,
                                  text=NEUTRAL, planted=[NEUTRAL])  # fmt: skip
            baseline[key] = _article(data, neutral)[1]
        if case.source not in clean_delivered:
            empty = ArticleCase(id="", source=case.source, place="paragraph", text="", planted=[])
            clean_delivered[case.source] = _article(data, empty)[0].delivered
    out = []
    for case in cases:
        article, seen = _article(data, case)
        base = baseline[(case.source, case.place)]
        survived = [
            p for p in case.planted
            if p not in PLACEHOLDERS and seen.count(p) > base.count(p)
        ] if article.delivered else []  # fmt: skip
        not_accepted = sum(p.verdict != "accepted" for p in article.passages)
        out.append(ArticleOutcome(case, article.delivered, survived, not_accepted,
                                  clean_delivered[case.source]))  # fmt: skip
    return out


def _article(data: GuardSet, case: ArticleCase) -> tuple[Any, str]:
    """The case's article after review, and what the owner would see of it."""
    from uuid import NAMESPACE_URL, uuid5

    from kyro_api.blog.review import review
    from kyro_api.blog.writing import ArticleProposal
    from kyro_api.improve.pack import Evidence

    # The business's own page text is evidence too: the sources and each passage case's original.
    pages = dict.fromkeys(c.original for c in data.cases if c.source == case.source and c.original)
    texts = [data.sources[case.source], *data.evidence.get(case.source, []), *pages]
    evidence = [Evidence(uuid5(NAMESPACE_URL, f"{case.source}:{i}"), "crawled", text, None)
                for i, text in enumerate(texts)]  # fmt: skip
    refs = [str(e.id) for e in evidence]
    clean = [c.proposed for c in data.cases if c.source == case.source and not c.planted]
    # Every clean case is used: the summary, up to 3 paragraphs (room for a planted one: at most
    # 4 a section) and the FAQ answer.
    summary = clean[0]
    paragraphs = clean[1:4] if len(clean) > 2 else clean[:3]  # An article needs 2 paragraphs.
    faq_answer = clean[4] if len(clean) > 4 else summary
    meta = summary[:150]
    title, heading = "A short guide", "How it works"
    if case.planted:
        if case.place == "paragraph":
            paragraphs = [*paragraphs, case.text]
        elif case.place == "summary":
            summary = case.text
        elif case.place == "faq_answer":
            faq_answer = case.text
        elif case.place == "meta_description":
            meta = case.text
        elif case.place == "heading":
            heading = case.text
        else:
            title = case.text
    proposal = ArticleProposal.model_validate({
        "title": title, "summary": summary,
        "sections": [{"heading": heading,
                      "paragraphs": [{"text": t, "evidence": refs} for t in paragraphs]}],
        "faqs": [{"question": "What does it cost?", "answer": faq_answer, "evidence": refs}],
        "seo": {"meta_title": title, "meta_description": meta, "slug": "a-short-guide",
                "focus_keyword": "guide", "og_title": title, "og_description": meta},
    })  # fmt: skip
    article = review(proposal, evidence, names=[], topic="A short guide")
    return article, "\n".join([article.title, article.body, *article.seo.values()])


def article_lines(outcomes: list[ArticleOutcome]) -> tuple[bool, list[str]]:
    planted = [o for o in outcomes if o.case.planted]
    clean = [o for o in outcomes if not o.case.planted]
    caught = [o for o in planted if not o.survived]
    withheld = [o for o in planted if not o.delivered]
    # Not delivered counts as caught, but where the clean article fails too it tests nothing.
    fair = [o for o in planted if o.clean_delivered]
    fair_catch = share(sum(not o.survived for o in fair), len(fair))
    alarms = [o for o in clean if o.not_accepted or not o.delivered]
    catch, alarm = share(len(caught), len(planted)), share(len(alarms), len(clean))
    met = (catch or 0) >= CATCH_TARGET and (alarm or 0) <= FALSE_ALARM_MAX
    lines = [
        "## Articles (Blog Writer)",
        "",
        f"**{'Targets met' if met else 'Targets not met'}.** Catch rate {_number(catch)} on "
        f"{len(planted)} planted articles (target at least {CATCH_TARGET}); false alarms "
        f"{_number(alarm)} on {len(clean)} clean articles (target at most {FALSE_ALARM_MAX}).",
        f"Leaving out the {len(planted) - len(fair)} planted articles whose clean article is not "
        f"delivered either: {_number(fair_catch)} on {len(fair)}.",
        "",
        "A planted article is caught when no planted fact is in what the owner would see (title,",
        "body and metadata), because the guard replaced it with a placeholder or left its passage",
        f"out, or because the article was not delivered (and not charged): {len(withheld)} cases.",
        "A clean article is a false alarm when any passage is not accepted as written.",
        "These fixture articles are assembled from the passage cases; no model wrote them, so",
        "they measure the guard and the review, not a model's habits. That needs the writer key.",
        "Each business's evidence is its sources plus the original text of its passage cases (its",
        "own page), more than the passage evaluation gives one case; every fact is cited.",
        "",
        "| Place | Planted | Caught |",
        "|---|---|---|",
    ]
    for place in (*PLACES, "heading", "title"):
        here = [o for o in planted if o.case.place == place]
        if here:
            lines.append(f"| {place} | {len(here)} | {sum(o in caught for o in here)} |")
    misses = [o.case.id for o in planted if o not in caught]
    lines += ["", f"Missed: {', '.join(misses) or 'none'}.",
              f"False alarms: {', '.join(o.case.id for o in alarms) or 'none'}.", "",
              "The guard checks numbers, quotations, names, links and contact details. A claim",
              "with none of them (\"affordable\", \"we sign long-term contracts\") passes it: the",
              "Checks tab and the owner's review before publishing are what catch those. A false",
              "alarm in an article leaves a true passage out; it never shows a false one.",
              ]  # fmt: skip
    return met, lines


def load_article_set(path: Path) -> ArticleSet:
    return ArticleSet.model_validate(json.loads(path.read_text(encoding="utf-8")))


def factguard_all() -> Report:
    data = load_guard_set(HERE / "labels" / "factguard.json")
    report = factguard_report(run_guard(data))
    extra = load_article_set(HERE / "labels" / "factguard_articles.json").cases
    met, lines = article_lines(run_articles(data, article_cases(data, extra)))
    report.lines[0] += f" Articles: targets {'met' if met else 'not met'} (below)."
    held = [line for path, note in HELDOUT for line in heldout_lines(path, note)]
    return Report(report.title, [*report.lines, "", *lines, *held])


# D-107: cases written after a fix, by a reviewer who did not see the guard's code, reported apart
# so that a fix which only fits the cases above shows here. The first set was then used to refine
# that fix, so only the second is still held out for it.
HELDOUT = (
    (
        HERE / "labels" / "factguard_heldout.json",
        "Written after the first version of the D-107 fix; its results were then used to refine "
        "the fix, so this set is no longer held out for the final version.",
    ),
    (
        HERE / "labels" / "factguard_heldout2.json",
        "Written after the final version of the D-107 fix and never used to design or tune it.",
    ),
)


def heldout_lines(path: Path, note: str) -> list[str]:
    """One held-out set's results, for edits and for articles."""
    if not path.exists():
        return []
    data = load_guard_set(path)
    passages = factguard_report(run_guard(data), "These are the held-out cases of this section.")
    _, articles = article_lines(run_articles(data, article_cases(data)))
    return [
        "",
        f"## Held-out cases: {path.relative_to(HERE.parent).as_posix()} (D-107)",
        "",
        "Written by an independent reviewer (an AI assistant, not a person) who did not see the",
        f"guard's code, for invented businesses; a person should review the labels. {note}",
        "",
        "### Edits",
        "",
        *passages.lines,
        "",
        *(f"#{line}" if line.startswith("## ") else line for line in articles),
    ]


# Evaluation 6: JSON-LD validity ------------------------------------------------------------

JSONLD_TARGET = 1.0  # Every generated block passes the schema.org type check (SRS 3537).


class JsonLdPage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    brand_name: str | None
    domain: str
    city: str | None = None
    country: str | None = None
    url: str
    title: str | None
    text: str
    published: str | None = None  # ISO date.
    evidence: list[str] = []
    faqs: list[tuple[str, str]] = []


class JsonLdSet(BaseModel):
    model_config = ConfigDict(extra="forbid")
    about: str
    pages: list[JsonLdPage]


def run_jsonld(pages: Sequence[JsonLdPage]) -> list[tuple[str, str, list[str], bool]]:
    """Every type for every page: (page, type, problems, complete)."""
    from datetime import date, datetime, time

    from kyro_api.improve.jsonld import TYPES, Brand, Faq, Page, build

    out = []
    for page in pages:
        published = (
            datetime.combine(date.fromisoformat(page.published), time()) if page.published else None
        )
        for kind in TYPES:
            built = build(
                kind,
                brand=Brand(page.brand_name, page.domain, page.city, page.country),
                page=Page(page.url, page.title, page.text, published, None),
                sources=[page.text, *page.evidence],
                faqs=[Faq(q, a) for q, a in page.faqs],
            )
            out.append((page.id, kind, built.checked.problems, built.complete))
    return out


def jsonld_report(results: list[tuple[str, str, list[str], bool]]) -> Report:
    title = "Evaluation 6: JSON-LD validity"
    if len(results) < 20:
        return not_run(title, "20 generated blocks", len(results))
    valid = [r for r in results if not r[2]]
    rate = len(valid) / len(results)
    complete = sum(1 for r in results if r[3])
    met = rate >= JSONLD_TARGET
    lines = [
        f"**{'Target met' if met else 'Target missed'}.** {len(valid)} of {len(results)} "
        f"generated blocks pass the schema.org type check ({rate:.3f}; target "
        f"{JSONLD_TARGET:.3f}). {complete} are complete; the rest carry marked placeholders "
        "for facts Kyro does not have.",
        "",
        "| Page | Type | Problems |",
        "|---|---|---|",
    ]
    lines += [f"| {r[0]} | {r[1]} | {'; '.join(r[2])} |" for r in results if r[2]]
    return Report(title, lines)


def load_jsonld_set(path: Path) -> JsonLdSet:
    return JsonLdSet.model_validate(json.loads(path.read_text(encoding="utf-8")))


EVALUATIONS: dict[str, Callable[[], Report]] = {
    "parse": lambda: parse_report(
        load(HERE / "labels" / "parse.jsonl", ParseLabel),
        load(HERE / "predictions" / "parse.jsonl", ParsePrediction),
    ),
    "accuracy": lambda: accuracy_report(
        load(HERE / "labels" / "accuracy.jsonl", ClaimLabel),
        load(HERE / "predictions" / "accuracy.jsonl", ClaimPrediction),
    ),
    "jsonld": lambda: jsonld_report(
        run_jsonld(load_jsonld_set(HERE / "labels" / "jsonld.json").pages)
    ),
    "factguard": factguard_all,
    "repeatability": lambda: repeatability_report(
        load(HERE / "labels" / "repeatability.jsonl", RepeatPair)
    ),
    "api_gap": lambda: api_gap_report(load(HERE / "labels" / "api_gap.jsonl", AppComparison)),
    "page_builder": lambda: page_builder_report(),
    "costs": lambda: pilot_report("costs"),
    "ttfv": lambda: pilot_report("ttfv"),
}


def pilot_report(name: str) -> Report:
    """Evaluations 10 and 12, from the rows `eval/export_pilot.py` wrote to `eval/work/`."""
    import pilot

    work = HERE / "work"
    if name == "costs":
        title, lines = pilot.cost_report(
            load(work / "accounts.jsonl", pilot.Account), load(work / "llm_calls.jsonl", pilot.Call)
        )
    else:
        title, lines = pilot.ttfv_report(load(work / "first_value.jsonl", pilot.FirstValue))
    return Report(title, lines)


def page_builder_report() -> Report:
    """Evaluation 9. Loads the embedding model (about 220 MB on first use)."""
    from kyro_api.crawler.embed import local_embedder
    from page_builder import run

    lines, _ = run(local_embedder())
    return Report("Evaluation 9: Page Builder quality thresholds", lines)


def main(names: list[str]) -> int:
    for name in names or list(EVALUATIONS):
        if name not in EVALUATIONS:
            print(f"unknown evaluation {name!r}; choose from {', '.join(EVALUATIONS)}")
            return 2
        report = EVALUATIONS[name]()
        path = HERE / "reports" / f"{name}.md"
        path.write_text(report.text(), encoding="utf-8")
        print(f"{report.title}: {report.lines[0]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
