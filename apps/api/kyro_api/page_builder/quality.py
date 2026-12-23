"""Page quality checks: similarity, unique share and unique facts (FR-6.7, BR-41, Algorithm 13,
FT-70, D-102).

For each page of a batch:
- similarity: the highest cosine similarity of its text to any other page of the batch;
- unique share: the share of its words that are not words of the template's fixed text;
- unique facts: the number of distinct facts from its row.

A page is flagged when its similarity is above `similarity_max`, its unique share is below
`unique_share_min`, or it has fewer facts than `facts_min`. The thresholds are configuration
(`Settings.page_builder_*`), calibrated on the labelled sets of evaluation 9 (D-102). Flagged
pages can still be exported, with the warning that many thin pages can harm the whole site.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from kyro_api.crawler.embed import Embedder, cosine
from kyro_api.page_builder import template as templates
from kyro_api.text import fold

WARNING = (
    "Publishing many near-identical pages can harm your whole site in search. Add real, "
    "different facts to flagged pages before you publish them."
)


@dataclass(frozen=True)
class Thresholds:
    similarity_max: float
    unique_share_min: float
    facts_min: int

    def stored(self) -> dict[str, Any]:
        return {"similarity_max": self.similarity_max, "unique_share_min": self.unique_share_min,
                "facts_min": self.facts_min}  # fmt: skip


@dataclass(frozen=True)
class PageInput:
    values: dict[str, str]
    facts: list[str]
    opening: str = ""  # Empty before the model writes it.
    faq_answer: str = ""


@dataclass(frozen=True)
class Result:
    similarity: float
    most_similar: int | None  # The index of the closest page.
    unique_share: float
    facts: int
    flags: list[str]  # "similar", "low_unique_share", "few_facts".

    @property
    def flagged(self) -> bool:
        return bool(self.flags)

    def stored(self) -> dict[str, Any]:
        return {"similarity": round(self.similarity, 4), "most_similar": self.most_similar,
                "unique_share": round(self.unique_share, 4), "facts": self.facts,
                "flags": self.flags}  # fmt: skip


def _fields(body: templates.Body) -> list[str]:
    texts = [body.title, body.facts_heading]
    for section in body.sections:
        texts += [section.heading, section.text]
    if body.faq:
        texts.append(body.faq_question)
    return texts


def page_text(body: templates.Body, brand: str, page: PageInput) -> str:
    """What a reader sees on the page, as plain text, without the metadata."""
    values = page.values | {templates.BRAND: brand}
    fixed = [templates.fill(text, values, html=False) for text in _fields(body)]
    return "\n".join([fixed[0], page.opening, fixed[1], *page.facts, *fixed[2:], page.faq_answer])


def fixed_words(body: templates.Body, brand: str, variables: Sequence[str]) -> frozenset[str]:
    """Words of the template that stay the same on every page: the brand's name too."""
    blank = dict.fromkeys(variables, "") | {templates.BRAND: brand}
    texts = [templates.fill(text, blank, html=False) for text in _fields(body)]
    return frozenset(word for text in [*texts, brand] for word in fold(text).split())


def variable_text(page: PageInput) -> str:
    """Only what changes from page to page: the values, the facts and the written parts."""
    return "\n".join([*page.values.values(), page.opening, *page.facts, page.faq_answer]).strip()


def unique_share(text: str, fixed: frozenset[str]) -> float:
    words = fold(text).split()
    return sum(word not in fixed for word in words) / len(words) if words else 0.0


def check(
    texts: Sequence[str],
    facts: Sequence[int],
    fixed: frozenset[str],
    embed: Embedder,
    limits: Thresholds,
    compare: Sequence[str] | None = None,
) -> list[Result]:
    """Algorithm 13 over one batch. Similarity is measured on `compare` when given (the variable
    text of each page, D-102), else on the whole text. One page alone has nothing to be similar
    to."""
    embedded = list(compare if compare is not None else texts)
    vectors = embed(embedded) if len(texts) > 1 else [[] for _ in texts]
    results = []
    for i, text in enumerate(texts):
        others = [(cosine(vectors[i], vectors[j]), j) for j in range(len(texts)) if j != i]
        similarity, closest = max(others) if others else (0.0, None)
        share = unique_share(text, fixed)
        flags = []
        if similarity > limits.similarity_max:
            flags.append("similar")
        if share < limits.unique_share_min:
            flags.append("low_unique_share")
        if facts[i] < limits.facts_min:
            flags.append("few_facts")
        results.append(Result(similarity, closest, share, facts[i], flags))
    return results
