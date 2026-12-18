"""Competitor topic gaps (FR-3.3, FT-14, FT-35, D-056).

The pages of the brand and of its tracked competitors are clustered by meaning (KMeans on the mean
of each page's passage vectors). A cluster with competitor pages and none of the brand's is a
topic the competitors cover and the brand does not. The topic is named by the title of the
competitor page nearest the cluster's centre, so every row points at a real page.

The number of topics is chosen from the pages: the count from 2 to 12 with the best mean
silhouette. The "partial" threshold is a design default kept here with a version, not a calibrated
value (CLAUDE.md Section 3.5).
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

import numpy as np
from numpy.typing import NDArray

GAPS_VERSION = "2026-12-1"
MIN_COMPETITOR_PAGES = 6  # Fewer cannot form topics worth listing: an empty state says so.
MIN_OWN_PAGES = 1
MOST_CLUSTERS = 12
# Cosine similarity from which the brand's nearest page counts as partial coverage. A guess, to
# calibrate on labelled pages (Section 3.5).
PARTIAL_SIMILARITY = 0.6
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


def best_clustering(points: Matrix) -> NDArray[np.int64]:
    """The KMeans clustering with the best mean silhouette, from 2 to 12 topics. A tie keeps the
    fewer topics."""
    best: tuple[float, NDArray[np.int64]] | None = None
    for k in range(2, min(MOST_CLUSTERS, len(points) - 1) + 1):
        labels = kmeans(points, k)
        score = silhouette(points, labels)
        if best is None or score > best[0] + 1e-9:
            best = (score, labels)
    return best[1] if best else np.zeros(len(points), dtype=np.int64)


def find_gaps(pages: Sequence[Page]) -> list[Gap]:
    """Topics with competitor pages and none of the brand's, largest first."""
    own = [page for page in pages if page.competitor_id is None]
    theirs = [page for page in pages if page.competitor_id is not None]
    if len(theirs) < MIN_COMPETITOR_PAGES or len(own) < MIN_OWN_PAGES:
        raise TooFewPagesError
    points = _unit(np.array([page.vector for page in pages], dtype=np.float64))
    labels = best_clustering(points)
    own_rows = [i for i, page in enumerate(pages) if page.competitor_id is None]
    gaps = []
    for cluster in sorted(set(labels.tolist())):
        members = [i for i in np.flatnonzero(labels == cluster).tolist()]
        if any(pages[i].competitor_id is None for i in members):
            continue
        centre = _unit(points[members].mean(axis=0, keepdims=True))[0]
        members.sort(key=lambda i: (-float(points[i] @ centre), pages[i].url))
        similarities = points[own_rows] @ centre
        best = int(np.argmax(similarities))
        gaps.append(
            Gap(
                topic=topic_name(pages[members[0]]),
                competitor_ids=tuple(dict.fromkeys(pages[i].competitor_id for i in members)),  # type: ignore[misc]
                page_ids=tuple(pages[i].id for i in members),
                nearest_own_page=pages[own_rows[best]].id,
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
