"""Reddit threads that AI answers cite, and their Visibility Score (FR-7.3, FR-7.7, Algorithm 11,
FT-72, FT-88, BR-16, BR-39, D-090).

Everything comes from the citations in Kyro's stored answers. No Reddit page or API is ever
requested: Kyro does not know a thread's votes, comments, age or whether it is locked, so none
of them is shown.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from kyro_api.offsite.answers import Answer, Window
from kyro_api.offsite.sources import classify

RECENT = timedelta(days=7)
MIN_ENGINES = 2
MIN_ANSWERS = 3
MIN_SHARE = 0.10  # Of the tracked answers of the latest week.


@dataclass(frozen=True)
class Thread:
    key: str  # "/r/lahore/comments/abc/title", lower case.
    url: str
    title: str
    subreddit: str  # "r/lahore"
    engines: tuple[str, ...]
    times_cited: int  # Latest-week answers that cite it.
    tracked_answers: int
    brand_mentioned: bool  # In an answer that cited it.
    prompt_ids: tuple[UUID, ...]
    questions: tuple[str, ...]
    run_ids: tuple[UUID, ...]
    points: tuple[bool, bool, bool, bool, bool]  # Algorithm 11, lines 2 to 6.

    @property
    def score(self) -> int:
        return sum(self.points)

    @property
    def evidence(self) -> str:
        engines = len(self.engines)
        return (f"cited in {self.times_cited} of {self.tracked_answers} answers across {engines} "
                f"engine{'s' if engines != 1 else ''}")  # fmt: skip


def _title(url: str, given: str | None) -> str:
    if given and given.strip():
        return given.strip()
    slug = url.rstrip("/").rsplit("/", 1)[-1]
    return slug.replace("_", " ").replace("-", " ").strip() or url


def _citing(answers: tuple[Answer, ...]) -> dict[str, list[tuple[Answer, str, str | None]]]:
    found: dict[str, list[tuple[Answer, str, str | None]]] = {}
    for answer in answers:
        seen: set[str] = set()
        for citation in answer.citations:
            cited = classify(citation.url)
            if cited.kind == "reddit" and cited.key not in seen:
                seen.add(cited.key)
                found.setdefault(cited.key, []).append((answer, citation.url, citation.title))
    return found


def threads(window: Window, now: datetime) -> list[Thread]:
    """Threads cited in the latest week, best score first (Algorithm 11)."""
    latest = window.latest
    if not latest:
        return []
    previous_week = window.weeks[0] - timedelta(weeks=1)
    before = tuple(a for a in window.answers if a.week == previous_week)
    earlier = set(_citing(before))
    rows = []
    for key, hits in _citing(latest).items():
        answers = [a for a, _, _ in hits]
        engines = tuple(sorted({a.engine for a in answers}))
        title = next((t for _, _, t in hits if t and t.strip()), None)
        cited = classify(hits[0][1])
        prompts = list(dict.fromkeys(a.prompt_id for a in answers))
        questions = {a.prompt_id: a.question for a in answers}
        points = (
            any(now - a.answered_at <= RECENT for a in answers),
            len(engines) >= MIN_ENGINES,
            len(answers) >= MIN_ANSWERS,
            len(answers) >= MIN_SHARE * len(latest),
            key in earlier,
        )
        rows.append(Thread(
            key=key, url=hits[0][1], title=_title(hits[0][1], title),
            subreddit=cited.subreddit or "", engines=engines, times_cited=len(answers),
            tracked_answers=len(latest), brand_mentioned=any(a.names_brand for a in answers),
            prompt_ids=tuple(prompts), questions=tuple(questions[p] for p in prompts),
            run_ids=tuple(a.run_id for a in answers), points=points,
        ))  # fmt: skip
    rows.sort(key=lambda t: (-t.score, -t.times_cited, t.key))
    return rows


@dataclass(frozen=True)
class Community:
    name: str
    citations: int  # Latest-week answers that cite one of its threads.
    threads: int


def communities(found: list[Thread]) -> list[Community]:
    """FR-7.3: only communities that a stored citation names."""
    counts: dict[str, list[int]] = {}
    for thread in found:
        if not thread.subreddit:  # A short link names no community.
            continue
        entry = counts.setdefault(thread.subreddit, [0, 0])
        entry[0] += thread.times_cited
        entry[1] += 1
    return sorted((Community(n, c, t) for n, (c, t) in counts.items()),
                  key=lambda c: (-c.citations, c.name))  # fmt: skip
