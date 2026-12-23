"""Citation gaps (FR-7.1, FR-3.4, FT-21, D-090).

A source is a gap when, in the latest week of answers, it is cited in at least one answer that
names another business and not the brand, and in no answer that names the brand. Only
directories, review sites, media and video are gaps: Reddit threads go to the Reddit panel, and
a source of unknown kind is left out (`sources.py`). Every row keeps the answers behind it.

The priority rule is a design default, not a calibrated value (CLAUDE.md Section 3.5).
"""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal
from uuid import UUID

from kyro_api.offsite.answers import Answer, Window
from kyro_api.offsite.sources import Kind, classify

GAP_KINDS: tuple[Kind, ...] = ("directory", "review", "media", "video")
Priority = Literal["high", "medium", "low"]
HIGH_PROMPTS, HIGH_ENGINES = 3, 2  # High: at least 3 questions on at least 2 engines.
MEDIUM_PROMPTS, MEDIUM_ENGINES = 4, 2  # Medium: at least 4 questions, or 2 engines.
_RANK = {"high": 0, "medium": 1, "low": 2}


@dataclass(frozen=True)
class Gap:
    key: str  # The source's domain.
    kind: Kind
    example_url: str  # The page cited most often, to open.
    example_title: str | None
    cited_for: tuple[str, ...]  # Businesses the answers named instead, most often first.
    prompt_ids: tuple[UUID, ...]
    questions: tuple[str, ...]
    engines: tuple[str, ...]
    run_ids: tuple[UUID, ...]

    @property
    def priority(self) -> Priority:
        prompts, engines = len(self.prompt_ids), len(self.engines)
        if prompts >= HIGH_PROMPTS and engines >= HIGH_ENGINES:
            return "high"
        if prompts >= MEDIUM_PROMPTS or engines >= MEDIUM_ENGINES:
            return "medium"
        return "low"


def _ordered(values: Iterable[str]) -> tuple[str, ...]:
    counts: dict[str, int] = {}
    for value in values:
        counts[value] = counts.get(value, 0) + 1
    return tuple(sorted(counts, key=lambda v: (-counts[v], v)))


def cited_with_brand(answers: Iterable[Answer], window: Window) -> set[str]:
    return {
        classify(c.url).key
        for a in answers
        if a.names_brand
        for c in a.citations
        if not c.is_own and not window.excluded(c.domain)
    }


def gaps(window: Window) -> list[Gap]:
    answers = window.latest
    with_brand = cited_with_brand(answers, window)
    found: dict[str, list[tuple[Answer, str, str | None]]] = {}
    kinds: dict[str, Kind] = {}
    for answer in answers:
        if answer.names_brand or not answer.others:
            continue
        seen: set[str] = set()
        for citation in answer.citations:
            cited = classify(citation.url)
            if (citation.is_own or window.excluded(citation.domain) or cited.kind not in GAP_KINDS
                    or cited.key in with_brand or cited.key in seen):  # fmt: skip
                continue
            seen.add(cited.key)
            kinds[cited.key] = cited.kind
            found.setdefault(cited.key, []).append((answer, citation.url, citation.title))
    rows = []
    for key, hits in found.items():
        urls = _ordered(url for _, url, _ in hits)
        title = next((t for _, url, t in hits if url == urls[0] and t), None)
        prompts = list(dict.fromkeys(a.prompt_id for a, _, _ in hits))
        questions = {a.prompt_id: a.question for a, _, _ in hits}
        rows.append(Gap(
            key=key, kind=kinds[key], example_url=urls[0], example_title=title,
            cited_for=_ordered(n for a, _, _ in hits for n in a.others),
            prompt_ids=tuple(prompts), questions=tuple(questions[p] for p in prompts),
            engines=tuple(sorted({a.engine for a, _, _ in hits})),
            run_ids=tuple(a.run_id for a, _, _ in hits),
        ))  # fmt: skip
    rows.sort(key=lambda g: (_RANK[g.priority], -len(g.prompt_ids), -len(g.engines), g.key))
    return rows
