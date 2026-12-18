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
from kyro_api.improve.writer import Proposal


@dataclass(frozen=True)
class Reviewed:
    original: str
    proposed: str
    evidence_refs: list[UUID]
    why: str
    result: Result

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
    return out


_TAGS = re.compile(r"<[^>]*>")


def _plain(text: str) -> str:
    """The model's note to the owner, as plain text."""
    return _space(_TAGS.sub("", text))[:300]
