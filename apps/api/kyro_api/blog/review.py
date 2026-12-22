"""The fact guard on an article (FR-5.2, FR-5.3, BR-25, D-086).

Every passage the model wrote is new text: the title, the answer-first summary, each heading and
paragraph, each FAQ question and answer, and the SEO text. Each passes the fact guard (Algorithm
6) against the brand's live evidence only, with the brand's own names, its city and the target
questions as allowed names. Unsupported numbers and quotations become placeholders; a rejected
passage is left out of the article and kept, with its reason, for the Checks tab.

The article counts as delivered, and is charged, only when its summary survives and at least
`MIN_KEPT_PARAGRAPHS` paragraphs and half of all paragraphs do. Otherwise nothing is saved and the
credits are released (FR-5.2: no partial article).

`check` runs the same guard on text the owner wrote (Write my own, or after editing) and only
flags: it never changes the owner's text (FR-5.5).
"""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal
from uuid import UUID

from kyro_api.blog.writing import ArticleProposal
from kyro_api.improve.factguard import PLACEHOLDERS, Edit, Result, Source, validate
from kyro_api.improve.pack import Evidence

Kind = Literal["title", "summary", "heading", "paragraph", "faq_question", "faq_answer", "seo"]
MIN_KEPT_PARAGRAPHS = 2
_TAGS = re.compile(r"<[^>]*>")
# Markdown that would change the article's structure if it started a model's line.
_LEADING = re.compile(r"^\s*(?:#{1,6}\s|[-*+>]\s|\d+[.)]\s|```|\|)")
_SLUG = re.compile(r"[^a-z0-9]+")
_ORDER = {"accepted": 0, "placeholder": 1, "flagged": 2, "rejected": 3}


@dataclass(frozen=True)
class Passage:
    kind: Kind
    where: str  # The heading or SEO field it belongs to.
    text: str  # With placeholders for unsupported claims.
    verdict: str
    reasons: list[str]
    evidence_refs: list[UUID]

    @property
    def kept(self) -> bool:
        return self.verdict != "rejected"

    def stored(self) -> dict[str, Any]:
        return {"kind": self.kind, "where": self.where, "text": self.text,
                "verdict": self.verdict, "reasons": self.reasons,
                "evidence_refs": [str(r) for r in self.evidence_refs]}  # fmt: skip


@dataclass
class Article:
    title: str
    body: str  # Markdown.
    seo: dict[str, str]
    passages: list[Passage] = field(default_factory=list)

    @property
    def delivered(self) -> bool:
        summary = next((p for p in self.passages if p.kind == "summary"), None)
        paragraphs = [p for p in self.passages if p.kind == "paragraph"]
        kept = sum(p.kept for p in paragraphs)
        return bool(summary and summary.kept and kept >= MIN_KEPT_PARAGRAPHS
                    and 2 * kept >= len(paragraphs))  # fmt: skip


def plain(text: str) -> str:
    """One line of plain text: no tags, no Markdown that starts a block, single spaces."""
    line = " ".join(_TAGS.sub("", text).split())
    while _LEADING.match(line):
        line = _LEADING.sub("", line, count=1).strip()
    return line


def slug(text: str) -> str:
    return _SLUG.sub("-", text.casefold()).strip("-")[:80]


def _ids(values: Iterable[str]) -> list[UUID] | None:
    try:
        return [UUID(value) for value in values]
    except ValueError:
        return None


class _Guard:
    def __init__(self, evidence: Sequence[Evidence], names: Iterable[str]) -> None:
        self.sources = [Source(e.text, e.id) for e in evidence]
        self.names = [n for n in names if n]

    def __call__(self, kind: Kind, where: str, text: str, refs: Iterable[str] = ()) -> Passage:
        cleaned = plain(text)
        ids = _ids(refs)
        if ids is None:
            masked = validate(Edit("", cleaned), self.sources).text
            reason = "It cites evidence that is not in your evidence list."
            return Passage(kind, where, masked, "rejected", [reason], [])
        result: Result = validate(Edit("", cleaned, ids), self.sources, names=self.names)
        return Passage(kind, where, result.text, result.verdict, result.reasons, ids)


def review(
    proposal: ArticleProposal, evidence: Sequence[Evidence], *, names: Iterable[str]
) -> Article:
    guard = _Guard(evidence, names)
    out: list[Passage] = []
    title = guard("title", "Title", proposal.title)
    out.append(title)
    summary = guard("summary", "Summary", proposal.summary)
    out.append(summary)
    blocks: list[str] = [summary.text] if summary.kept else []
    for section in proposal.sections:
        heading = guard("heading", section.heading, section.heading)
        paragraphs = [guard("paragraph", heading.text, p.text, p.evidence)
                      for p in section.paragraphs]  # fmt: skip
        out.append(heading)
        out.extend(paragraphs)
        kept = [p.text for p in paragraphs if p.kept]
        if heading.kept and kept:
            blocks.append(f"## {heading.text}")
            blocks.extend(kept)
        elif not heading.kept:  # A section under a rejected heading is left out whole.
            out[-len(paragraphs):] = [_left_out(p) for p in paragraphs]  # fmt: skip
    faqs = []
    for faq in proposal.faqs:
        question = guard("faq_question", "FAQs", faq.question)
        answer = guard("faq_answer", question.text, faq.answer, faq.evidence)
        worse = max(question, answer, key=lambda p: _ORDER[p.verdict])
        if worse.verdict == "rejected":
            question, answer = _left_out(question), _left_out(answer)
        out += [question, answer]
        if question.kept and answer.kept:
            faqs += [f"### {question.text}", answer.text]
    if faqs:
        blocks += ["## FAQs", *faqs]
    seo = {}
    for name in ("meta_title", "meta_description", "focus_keyword", "og_title", "og_description"):
        found = guard("seo", name, getattr(proposal.seo, name))
        out.append(found)
        seo[name] = found.text if found.kept else ""
    seo["slug"] = slug(proposal.seo.slug) or slug(title.text)
    return Article(title.text if title.kept else "", "\n\n".join(blocks), seo, out)


def _left_out(passage: Passage) -> Passage:
    if not passage.kept:
        return passage
    return Passage(passage.kind, passage.where, passage.text, "rejected",
                   [*passage.reasons, "Left out with the rest of its block."],
                   passage.evidence_refs)  # fmt: skip


# Checks on text the owner wrote ----------------------------------------------------------------


def blocks_of(body: str) -> list[tuple[Kind, str, str]]:
    """The passages of a Markdown article: headings, paragraphs and list items, with the heading
    each belongs to. Code blocks are skipped: they are shown, not claimed."""
    found: list[tuple[Kind, str, str]] = []
    heading = ""
    fenced = False
    for raw in body.replace("\r\n", "\n").split("\n"):
        line = raw.strip()
        if line.startswith("```"):
            fenced = not fenced
            continue
        if fenced or not line:
            continue
        if line.startswith("#"):
            heading = line.lstrip("#").strip()
            found.append(("heading", heading, heading))
            continue
        found.append(("paragraph", heading, line))
    return found


def check(body: str, evidence: Sequence[Evidence], *, names: Iterable[str]) -> list[Passage]:
    """FR-5.5: what the guard would say about each passage. The verdicts are for the owner to
    read; the text returned is the owner's own, unchanged."""
    guard = _Guard(evidence, names)
    found = []
    for kind, where, text in blocks_of(body):
        result = guard(kind, where, text)
        reasons = [r.replace("replaced", "found") for r in result.reasons]
        verdict = "flagged" if result.verdict == "placeholder" and not any(
            p in text for p in PLACEHOLDERS
        ) else result.verdict  # fmt: skip
        found.append(Passage(kind, where, text, verdict, reasons, []))
    return found
