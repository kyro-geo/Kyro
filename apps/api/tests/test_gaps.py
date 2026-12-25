"""Competitor topic gaps (FR-3.3, FT-14, FT-35, D-056)."""

from uuid import UUID, uuid4

import numpy as np
import pytest
from kyro_api.gaps import (
    Gap,
    Page,
    TooFewPagesError,
    find_gaps,
    is_common_page,
    kmeans,
    topic_name,
)

RIVAL, OTHER = uuid4(), uuid4()


def near(axis: int, wobble: float, size: int = 8) -> list[float]:
    vector = [0.0] * size
    vector[axis] = 1.0
    vector[(axis + 1) % size] = wobble
    return vector


def page(competitor: UUID | None, axis: int, title: str, wobble: float = 0.05) -> Page:
    return Page(uuid4(), competitor, f"https://site.example/{title}", title, near(axis, wobble))


def site() -> list[Page]:
    """The brand writes about audits (axis 0). Its rivals also cover tax filing (axis 2) and
    company registration (axis 4)."""
    return [
        page(None, 0, "Audit services"),
        page(None, 0, "Audit checklist", 0.1),
        page(RIVAL, 0, "Our audits"),
        page(RIVAL, 2, "Annual return fees | Rival", 0.02),
        page(RIVAL, 2, "Tax filing deadlines", 0.08),
        page(OTHER, 2, "Filing your return", 0.06),
        page(OTHER, 4, "SECP registration guide - Other", 0.01),
        page(OTHER, 4, "Company registration costs", 0.07),
    ]


def test_topics_present_for_competitors_and_absent_for_the_brand() -> None:
    """FT-35: every topic listed is on a competitor's pages and on none of the brand's."""
    pages = site()
    gaps = find_gaps(pages)
    by_id = {p.id: p for p in pages}
    assert len(gaps) == 2
    tax, secp = gaps
    assert tax.topic in {"Annual return fees", "Tax filing deadlines", "Filing your return"}
    assert secp.topic in {"SECP registration guide", "Company registration costs"}
    assert set(tax.competitor_ids) == {RIVAL, OTHER} and secp.competitor_ids == (OTHER,)
    for gap in gaps:
        assert all(by_id[pid].competitor_id is not None for pid in gap.page_ids)
        assert gap.coverage == "none"
    assert all("audit" not in gap.topic.casefold() for gap in gaps)


def test_the_same_pages_give_the_same_gaps() -> None:
    pages = site()
    assert find_gaps(pages) == find_gaps(list(pages))


def test_a_near_own_page_is_partial_coverage() -> None:
    pages = [*site(), page(None, 3, "Annual filing for firms", 0.9)]
    gaps: list[Gap] = []
    try:
        gaps = find_gaps(pages)
    except TooFewPagesError:  # pragma: no cover - the fixture has enough pages
        pytest.fail("enough pages")
    partial = [gap for gap in gaps if gap.coverage == "partial"]
    assert all(gap.similarity is not None and gap.similarity >= 0.6 for gap in partial)


def test_too_few_pages_is_an_empty_state_not_a_guess() -> None:
    with pytest.raises(TooFewPagesError):
        find_gaps(site()[:5])
    with pytest.raises(TooFewPagesError):
        find_gaps([p for p in site() if p.competitor_id is not None])


def market(*, brand: list[int], rivals: dict[UUID, list[int]], each: int = 3) -> list[Page]:
    """Sites of one trade, as real ones are: every page shares a large part, every site has its own
    style, and only the smaller rest is the page's topic (D-113)."""
    rng = np.random.default_rng(7)
    size = 64
    shared = np.eye(size)[60] * 2
    pages = []
    for number, (site_id, topics) in enumerate([(None, brand), *rivals.items()]):
        style = np.eye(size)[50 + number] * 0.4
        for topic in topics:
            for copy in range(each):
                noise = rng.normal(0, 0.03, size)
                vector = shared + style + np.eye(size)[topic] + noise
                url = f"https://{number}.example/topic-{topic}-{copy}"
                pages.append(Page(uuid4(), site_id, url, f"Topic {topic}", vector.tolist()))
    return pages


def test_gaps_are_found_between_sites_of_one_trade() -> None:
    """Grouping all pages by the cleanest split mixed the brand's pages into the rivals' topics."""
    pages = market(brand=[0, 1, 2, 3], rivals={RIVAL: [0, 1, 10, 11], OTHER: [2, 11, 12, 13]})
    gaps = find_gaps(pages)
    # Every page on a topic the brand lacks is listed once, and no page on a topic it has. Two
    # related topics may share a row.
    missing = {p.id for p in pages if p.title in {"Topic 10", "Topic 11", "Topic 12", "Topic 13"}}
    listed = [page_id for gap in gaps for page_id in gap.page_ids]
    assert set(listed) == missing and len(listed) == len(missing)
    assert len(gaps) >= 2
    shared = next(gap for gap in gaps if set(gap.competitor_ids) == {RIVAL, OTHER})
    assert {p.title for p in pages if p.id in shared.page_ids} >= {"Topic 11"}


def test_no_gap_when_the_brand_covers_every_topic() -> None:
    assert find_gaps(market(brand=[0, 1, 2], rivals={RIVAL: [0, 1], OTHER: [1, 2]})) == []
    # All sites say nearly the same: what is left without the shared part is noise, not a topic.
    assert find_gaps(market(brand=[0], rivals={RIVAL: [0], OTHER: [0]})) == []


def test_pages_that_every_site_has_are_not_topics() -> None:
    common = Page(uuid4(), OTHER, "https://site.example/contact-us/", "Contact", near(6, 0.05))
    assert all(common.id not in gap.page_ids for gap in find_gaps([*site(), common]))
    assert is_common_page("https://a.example") and is_common_page("https://a.example/About.html")
    assert not is_common_page("https://a.example/services/audit")


def test_kmeans_is_deterministic_and_separates_clear_groups() -> None:
    points = np.array([near(i // 3 * 2, 0.01 * (i % 3)) for i in range(9)], dtype=np.float64)
    points /= np.linalg.norm(points, axis=1, keepdims=True)
    labels = kmeans(points, 3)
    assert len(set(labels[:3].tolist())) == len(set(labels[3:6].tolist())) == 1
    assert len(set(labels.tolist())) == 3
    assert kmeans(points, 3).tolist() == labels.tolist()


@pytest.mark.parametrize(
    ("title", "url", "name"),
    [
        ("Tax help | Rival Co", "https://r.example/tax", "Tax help"),
        ("Tax help \u2013 Rival Co", "https://r.example/tax", "Tax help"),
        (None, "https://r.example/secp-registration/", "secp registration"),
        ("  ", "https://r.example/", "r.example"),
    ],
)
def test_topic_names_come_from_the_page(title: str | None, url: str, name: str) -> None:
    assert topic_name(Page(uuid4(), RIVAL, url, title, [1.0])) == name
