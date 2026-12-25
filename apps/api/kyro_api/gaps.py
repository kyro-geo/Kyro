"""Competitor topic gaps (FR-3.3, FT-14, FT-35, D-056, D-113).

1. What every page of these sites shares (their common trade, country and style) is taken out of
   the page vectors, or every page of one market looks like every other.
2. Competitor pages close to one of the brand's pages are covered. Pages that every site has, such
   as About and Contact, are not topics.
3. The rest is clustered by meaning (KMeans on the mean of each page's passage vectors) into at
   most 20 topics: the count with the best silhouette among those whose topics hold together.

The topic is named by the title of the competitor page nearest the cluster's centre, so every row
points at a real page. The thresholds are design defaults kept here with a version. They were
chosen on the pages of three real sites, not calibrated on labelled pages (CLAUDE.md Section 3.5).
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from urllib.parse import urlsplit
from uuid import UUID

import numpy as np
from numpy.typing import NDArray

GAPS_VERSION = "2026-12-2"
MIN_COMPETITOR_PAGES = 6  # Fewer cannot form topics worth listing: an empty state says so.
MIN_OWN_PAGES = 1
MOST_CLUSTERS = 20
# Cosine similarity, after the shared part is taken out, from which a page of the brand covers a
# competitor's page, and from which it covers a topic in part.
COVERED_SIMILARITY = 0.45
PARTIAL_SIMILARITY = 0.3
# Before the shared part is taken out: pages this close say the same, whatever the other pages are.
SAME_PAGE_SIMILARITY = 0.95
# Topics are split until nine pages in ten are at least this close to their topic's centre.
TOPIC_SIMILARITY = 0.5
# All pages are one topic only when they are this close to the centre: two unrelated topics of the
# same size are 0.71 from theirs.
ONE_TOPIC_SIMILARITY = 0.75
LOOSE_SHARE = 0.1
# Addresses of pages that every site has.
_COMMON_PAGES = frozenset(
    {
        "", "home", "index", "about", "about-us", "contact", "contact-us", "team", "our-team",
        "offices", "our-offices", "career", "careers", "jobs", "services", "our-services", "blog",
        "blogs", "news", "all-news", "faq", "faqs", "reviews", "testimonials", "gallery",
        "book-a-call", "book-appointment", "login", "cart", "checkout", "privacy", "privacy-policy",
        "terms", "terms-and-conditions", "terms-of-service", "refund-policy", "cookie-policy",
        "sitemap",
    }
)  # fmt: skip
ITERATIONS = 50
SEED = 0  # The same pages give the same topics.

Matrix = NDArray[np.float64]


@dataclass(frozen=True)
class Page:
    id: UUID
    competitor_id: UUID | None  # None for the brand's own page.
    url: str
    title: str | None
    vector: Sequence[float]


@dataclass(frozen=True)
class Gap:
    topic: str
    competitor_ids: tuple[UUID, ...]
    page_ids: tuple[UUID, ...]  # The competitor pages in the topic, nearest the centre first.
    nearest_own_page: UUID | None
    similarity: float | None  # Of the nearest own page to the topic's centre.

    @property
    def coverage(self) -> str:
        if self.similarity is not None and self.similarity >= PARTIAL_SIMILARITY:
            return "partial"
        return "none"


class TooFewPagesError(Exception):
    pass


def _unit(rows: Matrix) -> Matrix:
    norms = np.linalg.norm(rows, axis=1, keepdims=True)
    return rows / np.where(norms == 0, 1, norms)


def kmeans(points: Matrix, k: int, *, seed: int = SEED) -> NDArray[np.int64]:
    """Spherical KMeans with k-means++ starts. Points must be unit vectors. Deterministic."""
    rng = np.random.default_rng(seed)
    count = len(points)
    k = min(k, count)
    centres = [points[int(rng.integers(count))]]
    for _ in range(1, k):
        distance = np.min(1 - points @ np.array(centres).T, axis=1).clip(min=0)
        total = distance.sum()
        pick = int(rng.choice(count, p=distance / total)) if total > 0 else int(rng.integers(count))
        centres.append(points[pick])
    centre = np.array(centres)
    labels = np.zeros(count, dtype=np.int64)
    for step in range(ITERATIONS):
        new = np.argmax(points @ centre.T, axis=1)
        if step and np.array_equal(new, labels):
            break
        labels = new
        for cluster in range(k):
            members = points[labels == cluster]
            if len(members):
                centre[cluster] = _unit(members.mean(axis=0, keepdims=True))[0]
    return labels


def silhouette(points: Matrix, labels: NDArray[np.int64]) -> float:
    """Mean silhouette with cosine distance. A point alone in its cluster scores 0."""
    distance = 1 - points @ points.T
    clusters = sorted(set(labels.tolist()))
    if len(clusters) < 2:
        return -1.0
    scores = []
    for i, own in enumerate(labels.tolist()):
        mates = labels == own
        if mates.sum() == 1:
            scores.append(0.0)
            continue
        inside = (distance[i, mates].sum()) / (mates.sum() - 1)
        outside = min(distance[i, labels == other].mean() for other in clusters if other != own)
        widest = max(inside, outside)
        scores.append(0.0 if widest == 0 else (outside - inside) / widest)
    return float(np.mean(scores))


def closeness(points: Matrix, labels: NDArray[np.int64]) -> float:
    """How close the pages are to the centre of their topic, leaving out the loosest tenth."""
    centres = np.zeros_like(points)
    for cluster in set(labels.tolist()):
        members = labels == cluster
        centres[members] = _unit(points[members].mean(axis=0, keepdims=True))[0]
    return float(np.quantile((points * centres).sum(axis=1), LOOSE_SHARE))


def topics_of(points: Matrix) -> NDArray[np.int64]:
    """The KMeans clustering with the best mean silhouette among those whose topics hold together.
    Silhouette alone favours two or three broad groups, often one for each website."""
    one = np.zeros(len(points), dtype=np.int64)
    if len(points) < 3 or closeness(points, one) >= ONE_TOPIC_SIMILARITY:
        return one
    best: tuple[float, NDArray[np.int64]] | None = None
    labels = one
    for k in range(2, min(MOST_CLUSTERS, len(points) - 1) + 1):
        labels = kmeans(points, k)
        if closeness(points, labels) < TOPIC_SIMILARITY:
            continue
        score = silhouette(points, labels)
        if best is None or score > best[0] + 1e-9:
            best = (score, labels)
    return best[1] if best else labels  # None holds together: the most topics allowed.


def is_common_page(url: str) -> bool:
    path = urlsplit(url).path.strip("/").casefold()
    return path.removesuffix(".html").removesuffix(".php") in _COMMON_PAGES


def find_gaps(pages: Sequence[Page]) -> list[Gap]:
    """Topics of competitor pages that no page of the brand covers, largest first."""
    own = [i for i, page in enumerate(pages) if page.competitor_id is None]
    theirs = [i for i, page in enumerate(pages) if page.competitor_id is not None]
    if len(theirs) < MIN_COMPETITOR_PAGES or len(own) < MIN_OWN_PAGES:
        raise TooFewPagesError
    whole = _unit(np.array([page.vector for page in pages], dtype=np.float64))
    points = _unit(whole - whole.mean(axis=0, keepdims=True))
    missing = [
        i
        for i in theirs
        if not is_common_page(pages[i].url)
        and float((points[own] @ points[i]).max()) < COVERED_SIMILARITY
        and float((whole[own] @ whole[i]).max()) < SAME_PAGE_SIMILARITY
    ]
    if not missing:
        return []
    labels = topics_of(points[missing])
    gaps = []
    for cluster in sorted(set(labels.tolist())):
        members = [missing[i] for i in np.flatnonzero(labels == cluster).tolist()]
        centre = _unit(points[members].mean(axis=0, keepdims=True))[0]
        members.sort(key=lambda i: (-float(points[i] @ centre), pages[i].url))
        similarities = points[own] @ centre
        best = int(np.argmax(similarities))
        gaps.append(
            Gap(
                topic=topic_name(pages[members[0]]),
                competitor_ids=tuple(dict.fromkeys(pages[i].competitor_id for i in members)),  # type: ignore[misc]
                page_ids=tuple(pages[i].id for i in members),
                nearest_own_page=pages[own[best]].id,
                similarity=round(float(similarities[best]), 4),
            )
        )
    gaps.sort(key=lambda gap: (-len(gap.page_ids), gap.topic.casefold()))
    return gaps


def topic_name(page: Page) -> str:
    """The page's title without the site name after a separator, or its address's last part."""
    title = (page.title or "").strip()
    if title:
        first = re.split("\\s+[|\u2013\u2014-]\\s+", title)[0].strip()
        return (first or title)[:200]
    path = page.url.rstrip("/").rsplit("/", 1)[-1]
    return (path.replace("-", " ").replace("_", " ").strip() or page.url)[:200]
