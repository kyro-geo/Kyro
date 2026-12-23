"""Algorithm 13: similarity, unique share and unique facts (FR-6.7, FT-70, D-102)."""

import hashlib
from collections.abc import Sequence

from kyro_api.crawler.embed import Vector, normalize
from kyro_api.page_builder import quality
from kyro_api.page_builder.template import Body, Section
from kyro_api.text import fold

LIMITS = quality.Thresholds(similarity_max=0.85, unique_share_min=0.18, facts_min=3)


def words_embedder(texts: Sequence[str]) -> list[Vector]:
    """Bag of words in 64 buckets: equal texts are 1.0 apart, unrelated texts near 0."""
    found = []
    for text in texts:
        vector = [0.0] * 64
        for word in fold(text).split():
            vector[hashlib.sha256(word.encode()).digest()[0] % 64] += 1
        found.append(normalize(vector))
    return found


BODY = Body(
    title="Plumber in {{ city }}",
    facts_heading="Jobs in {{ city }}",
    sections=[Section(heading="How we work", text="We confirm a time and the price first.")],
    faq=False,
    meta_title="Plumber in {{ city }} | {{ brand }}",
    hub_title="All areas",
)


def page(city: str, facts: list[str]) -> quality.PageInput:
    return quality.PageInput({"city": city}, facts)


def run(pages: list[quality.PageInput], *, variable: bool = True) -> list[quality.Result]:
    texts = [quality.page_text(BODY, "Pipe Pro", p) for p in pages]
    fixed = quality.fixed_words(BODY, "Pipe Pro", ["city"])
    compare = [quality.variable_text(p) for p in pages] if variable else None
    return quality.check(texts, [len(p.facts) for p in pages], fixed, words_embedder, LIMITS,
                         compare)  # fmt: skip


def test_each_check_flags_its_own_case() -> None:
    """FT-70 in small: a copied page is similar, a short one has few facts, a page of template
    words has a low unique share; a page of real, different facts passes."""
    copied = ["Van based in Gulberg", "Arrival in 45 minutes", "Geyser repairs in winter"]
    results = run([
        page("Lahore", copied),
        page("Karachi", copied),
        page("Multan", ["Bore pumps for farmhouses", "Two plumbers for big jobs"]),
        page("Quetta", ["Plumber", "Jobs", "How we work"]),
    ])  # fmt: skip
    assert "similar" in results[0].flags and "similar" in results[1].flags
    assert results[0].most_similar == 1
    assert results[2].flags == ["few_facts"]
    assert "low_unique_share" in results[3].flags
    assert all(0 <= r.unique_share <= 1 for r in results)


def test_good_pages_pass_and_one_page_has_nothing_to_compare() -> None:
    results = run([
        page("Lahore", ["Van based in Gulberg", "Arrival in 45 minutes", "Geyser repairs"]),
        page("Karachi", ["Office on Tariq Road", "Tanker water filters", "Sunday visits booked"]),
    ])  # fmt: skip
    assert [r.flags for r in results] == [[], []]
    alone = run([page("Lahore", ["One", "Two", "Three"])])
    assert alone[0].similarity == 0.0 and alone[0].most_similar is None


def test_the_template_counts_as_fixed_text() -> None:
    fixed = quality.fixed_words(BODY, "Pipe Pro", ["city"])
    assert {"plumber", "in", "how", "we", "work", "pipe", "pro"} <= fixed
    assert "lahore" not in fixed
    assert quality.unique_share("Plumber in Lahore", fixed) == 1 / 3
    assert quality.unique_share("", fixed) == 0.0
    assert quality.variable_text(page("Lahore", ["A fact"])) == "Lahore\n\nA fact"
