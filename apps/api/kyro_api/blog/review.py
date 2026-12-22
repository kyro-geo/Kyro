"""The fact guard on an article (FR-5.2, FR-5.3, BR-25, D-086).

Every passage the model wrote is new text: the title, the answer-first summary, each heading and
paragraph, each FAQ question and answer, and the SEO text. Each passes the fact guard (Algorithm
6) against the brand's live evidence only, with the brand's own names, its city and the target
questions as allowed names. Unsupported numbers and quotations become placeholders. A passage
the guard rejects, or flags (a name or a changed condition that no evidence supports), is left
out of the article and kept, with its reason, for the Checks tab: model-written text gets no
"confirm anyway" (BR-25). Model text is plain text: tags, angle brackets and link or image
syntax are removed before the guard, so nothing it writes becomes markup on the owner's site.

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
# Link and image syntax, angle brackets (tags, comments, autolinks) and stray brackets. The
# placeholders are kept whole; a bracket after one cannot start a link either.
_MARKUP = re.compile(r"[<>\[\]]")
_PLACEHOLDER = re.compile("(" + "|".join(re.escape(p) for p in PLACEHOLDERS) + ")")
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
        return self.verdict in ("accepted", "placeholder")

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
    """One line of plain text: no tags, no link or image syntax, no Markdown that starts a
    block, single spaces. The placeholders stay as they are."""
    parts = _PLACEHOLDER.split(_TAGS.sub("", text))
    line = "".join(part if part in PLACEHOLDERS else _MARKUP.sub(" ", part) for part in parts)
    line = " ".join(line.replace("](", "] (").split())
    while _LEADING.match(line):
        line = _LEADING.sub("", line, count=1).strip()
    return line


def slug(text: str) -> str:
    """From guarded text only, without its placeholders: the model's own slug could carry a
    number or a phone that no evidence supports."""
    return _SLUG.sub("-", _PLACEHOLDER.sub(" ", text).casefold()).strip("-")[:80]


def _ids(values: Iterable[str]) -> list[UUID] | None:
    try:
        return [UUID(value) for value in values]
    except ValueError:
        return None


class _Guard:
    """`strict` for model text: a flagged passage is rejected, since nobody confirms it."""

    def __init__(self, evidence: Sequence[Evidence], names: Iterable[str], *, strict: bool) -> None:
        self.sources = [Source(e.text, e.id) for e in evidence]
        self.names = [n for n in names if n]
        self.strict = strict

    def __call__(self, kind: Kind, where: str, text: str, refs: Iterable[str] = ()) -> Passage:
        cleaned = plain(text)
        ids = _ids(refs)
        if ids is None:
            masked = validate(Edit("", cleaned), self.sources).text
            reason = "It cites evidence that is not in your evidence list."
            return Passage(kind, where, masked, "rejected", [reason], [])
        # Model text is new text: a known number with other words beside it is left out, not
        # given a placeholder that keeps the wrong words (eval 3, articles).
        result: Result = validate(Edit("", cleaned, ids), self.sources, names=self.names,
                                  reframed=self.strict)  # fmt: skip
        if self.strict and result.verdict == "flagged":
            reasons = [*result.reasons, "Left out: no evidence supports it."]
            return Passage(kind, where, result.text, "rejected", reasons, ids)
        return Passage(kind, where, result.text, result.verdict, result.reasons, ids)


def review(
    proposal: ArticleProposal,
    evidence: Sequence[Evidence],
    *,
    names: Iterable[str],
    topic: str = "",
) -> Article:
    """`topic` is the title when the model's own title does not pass the guard."""
    guard = _Guard(evidence, names, strict=True)
    out: list[Passage] = []
    title = guard("title", "Title", proposal.title)
    out.append(title)
    summary = guard("summary", "Summary", proposal.summary)
    out.append(summary)
    blocks: list[str] = [summary.text] if summary.kept else []
    for section in proposal.sections:
        heading = guard("heading", "Heading", section.heading)
        heading = Passage(heading.kind, heading.text, heading.text, heading.verdict,
                          heading.reasons, heading.evidence_refs)  # fmt: skip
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
        if not worse.kept:
            question, answer = _left_out(question), _left_out(answer)
        out += [question, answer]
        if question.kept and answer.kept:
            faqs += [f"### {question.text}", answer.text]
    if faqs:
        blocks += ["## FAQs", *faqs]
    heading_text = title.text if title.kept else plain(topic)
    seo, passages = _seo(guard, proposal.seo, heading_text)
    out += passages
    return Article(heading_text, "\n\n".join(blocks), seo, out)


SEO_FIELDS = ("meta_title", "meta_description", "focus_keyword", "og_title", "og_description")


def _seo(guard: _Guard, proposed: Any, title: str) -> tuple[dict[str, str], list[Passage]]:
    passages = [guard("seo", name, getattr(proposed, name)) for name in SEO_FIELDS]
    seo = {p.where: p.text if p.kept else "" for p in passages}
    # The model's slug only when each of its words is in guarded text (or the title): otherwise
    # a number or a phone that no evidence supports could reach the URL.
    allowed = set(slug(" ".join([title, seo["meta_title"], seo["focus_keyword"]])).split("-"))
    found = slug(proposed.slug)
    seo["slug"] = (found if found and set(found.split("-")) <= allowed
                   else slug(seo["focus_keyword"]) or slug(title) or "article")  # fmt: skip
    return seo, passages


def guard_seo(
    proposed: Any, evidence: Sequence[Evidence], *, names: Iterable[str], title: str
) -> tuple[dict[str, str], list[Passage]]:
    """Suggest metadata: the same guard as an article's SEO text. A field left out is ""."""
    return _seo(_Guard(evidence, names, strict=True), proposed, title)


def _left_out(passage: Passage) -> Passage:
    if passage.verdict == "rejected":
        return passage
    return Passage(passage.kind, passage.where, passage.text, "rejected",
                   [*passage.reasons, "Left out with the rest of its block."] if passage.kept
                   else passage.reasons,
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
    guard = _Guard(evidence, names, strict=False)
    found = []
    for kind, where, text in blocks_of(body):
        result = guard(kind, where, text)
        reasons = [r.replace("replaced", "found") for r in result.reasons]
        # The guard put a placeholder where the owner wrote a number or a quotation: that claim
        # is unsupported, even when the passage already had a placeholder of its own.
        added = sum(result.text.count(p) for p in PLACEHOLDERS) > sum(
            text.count(p) for p in PLACEHOLDERS
        )
        verdict = "flagged" if result.verdict == "placeholder" and added else result.verdict
        found.append(Passage(kind, where, text, verdict, reasons, []))
    return found
