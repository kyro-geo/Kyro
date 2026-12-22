"""Checks the writing model's proposal before anyone sees it (FR-4.2, FR-4.8, D-061).

Each edit must quote the target passage it replaces, cite only evidence that was in its context
pack, and pass the fact guard against the page and that evidence. The verdicts are the guard's;
nothing here asks a model.
"""

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from uuid import UUID

from kyro_api.improve.factguard import Edit, KeyPoints, Result, Source, validate
from kyro_api.improve.pack import ContextPack, _data
from kyro_api.improve.writer import Proposal, ProposedFaq


@dataclass(frozen=True)
class Reviewed:
    original: str
    proposed: str
    evidence_refs: list[UUID]
    why: str
    result: Result
    question: str | None = None  # An FAQ pair: its question; `proposed` is its answer.
    answers: str | None = None  # The context pack's question it answers.

    @property
    def delivered(self) -> bool:
        """Shown to the user as something to use or complete. A rejected edit is shown with its
        reason, but it is never charged for."""
        return self.result.verdict != "rejected"


@dataclass
class Review:
    edits: list[Reviewed] = field(default_factory=list)

    @property
    def delivered(self) -> int:
        return sum(edit.delivered for edit in self.edits)


def _space(text: str) -> str:
    return " ".join(text.split())


def _refused(reason: str, proposed: str, sources: list[Source]) -> Result:
    """Rejected before the guard's own checks; its text still hides unsupported claims, because
    a rejected edit is shown with its reason."""
    masked = validate(Edit("", proposed), sources).text
    return Result("rejected", masked, [reason], KeyPoints())


def _ids(values: Iterable[str]) -> list[UUID] | None:
    try:
        return [UUID(value) for value in values]
    except ValueError:
        return None


def review(
    pack: ContextPack,
    proposal: Proposal,
    *,
    names: Iterable[str] = (),
    similarity: Callable[[str, str], float] | None = None,
) -> Review:
    target = _space(pack.target.text)
    escaped = _space(_data(pack.target.text))
    sources = [Source("\n".join(p.text for p in pack.page) or pack.target.text)] + [
        Source(e.text, e.id) for e in pack.evidence
    ]
    names = list(names)
    used: list[str] = []
    out = Review()
    for edit in proposal.edits:
        original = _space(edit.original)
        refs = _ids(edit.evidence)
        if original and original not in target:
            # The model saw the text with angle brackets escaped; map a quotation of that back.
            if original in escaped:
                start = escaped.index(original)
                original = target[start : start + len(original)]
            else:
                result = _refused(
                    "It does not quote the passage it replaces.", edit.proposed, sources
                )
                quoted = validate(Edit("", edit.original), sources).text  # Not the page's text.
                out.edits.append(Reviewed(quoted, result.text, [], _plain(edit.why), result))
                continue
        if refs is None:
            result = _refused(
                "It cites evidence that is not in your evidence list.", edit.proposed, sources
            )
        elif original and any(original in other or other in original for other in used):
            result = _refused(
                "It changes text that another edit already changes.", edit.proposed, sources
            )
        else:
            result = validate(
                Edit(original, edit.proposed, refs), sources, names=names, similarity=similarity
            )
        if original:
            used.append(original)
        out.edits.append(Reviewed(original, result.text, refs or [], _plain(edit.why), result))
    for faq in proposal.faqs:
        out.edits.append(_faq(pack, faq, sources, names, similarity))
    return out


def _masked(text: str, limit: int = 1_000) -> str:
    """The stored question: masking can make it longer. Cut at a word, so no placeholder is
    split; the column holds 1,000 characters."""
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0]


_ORDER = {"accepted": 0, "placeholder": 1, "flagged": 2, "rejected": 3}


def _faq(
    pack: ContextPack,
    faq: ProposedFaq,
    sources: list[Source],
    names: list[str],
    similarity: Callable[[str, str], float] | None,
) -> Reviewed:
    """FR-4.3: an FAQ pair is new text. Its question and its answer each pass the fact guard; the
    pair takes the worse verdict. It must answer one of the pack's questions."""
    refs = _ids(faq.evidence)
    # Cut before masking, so a placeholder is never cut in half (the model's limit is 300 too).
    question = validate(Edit("", _space(faq.question)[:300]), sources, names=names)
    if not faq.question.strip():
        answer = _refused("It has no question.", faq.answer, sources)
        answers = None
    elif not 1 <= faq.question_number <= len(pack.prompts):
        answer = _refused("It does not answer one of the questions for this page.", faq.answer,
                          sources)  # fmt: skip
        answers = None
    elif refs is None:
        answer = _refused("It cites evidence that is not in your evidence list.", faq.answer,
                          sources)  # fmt: skip
        answers = pack.prompts[faq.question_number - 1][:500]
    else:
        answer = validate(Edit("", faq.answer, refs), sources, names=names, similarity=similarity)
        answers = pack.prompts[faq.question_number - 1][:500]  # Stored label: at most 500.
    worse = max(question, answer, key=lambda r: _ORDER[r.verdict])
    reasons = [*question.reasons, *(r for r in answer.reasons if r not in question.reasons)]
    result = Result(worse.verdict, answer.text, reasons, answer.key_points)
    asked = _masked(question.text) or "(no question)"
    return Reviewed("", answer.text, refs or [], _plain(faq.why), result, question=asked,
                    answers=answers)  # fmt: skip


_TAGS = re.compile(r"<[^>]*>")


def _plain(text: str) -> str:
    """The model's note to the owner, as plain text."""
    return _space(_TAGS.sub("", text))[:300]
