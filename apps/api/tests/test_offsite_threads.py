"""Reddit threads and the Visibility Score (FR-7.3, FR-7.7, Algorithm 11, FT-72, FT-88)."""

from datetime import UTC, date, datetime, timedelta
from uuid import UUID, uuid4

from kyro_api.offsite.answers import Answer, Citation, Window
from kyro_api.offsite.sources import domain_of
from kyro_api.offsite.threads import communities, threads

WEEK = date(2026, 12, 14)
NOW = datetime(2026, 12, 18, tzinfo=UTC)
T1 = "https://www.reddit.com/r/pakistan/comments/aa1/best_chartered_accountant/"
T2 = "https://www.reddit.com/r/lahore/comments/bb2/audit_firm_gulberg/"


def run(
    prompt: UUID,
    urls: tuple[str, ...],
    *,
    engine: str = "chatgpt",
    week: date = WEEK,
    brand: bool = False,
    days: int = 1,
    title: str | None = None,
) -> Answer:
    return Answer(
        run_id=uuid4(), prompt_id=prompt, question=f"question {prompt}", engine=engine, week=week,
        answered_at=datetime.combine(week, datetime.min.time(), UTC) + timedelta(days=days),
        names_brand=brand, others=(),
        citations=tuple(Citation(u, title, domain_of(u), False) for u in urls),
    )  # fmt: skip


def window(found: list[Answer]) -> Window:
    weeks = tuple(sorted({a.week for a in found}, reverse=True))
    return Window(weeks, tuple(found), "zafar.example", frozenset())


def test_scores_follow_algorithm_11() -> None:
    """FT-88: each point from its rule, on a citation fixture of 20 tracked answers."""
    p = [uuid4() for _ in range(20)]
    answers = [
        run(p[0], (T1,), title="Best chartered accountant for small business in Lahore?"),
        run(p[1], (T1, T1), engine="perplexity"),  # Twice in one answer counts once.
        run(p[2], (T1,)),
        run(p[3], (T2,), brand=True, days=-20),  # Not within 7 days of NOW.
        *[run(q, ("https://example.com/x",)) for q in p[4:20]],
        run(p[0], (T1,), week=WEEK - timedelta(weeks=1)),  # The week before.
    ]
    first, second = threads(window(answers), NOW)
    assert first.key == "/r/pakistan/comments/aa1/best_chartered_accountant"
    assert first.title == "Best chartered accountant for small business in Lahore?"
    # Recent, 2 engines, 3 answers, 3 of 20 is 15%, and cited the week before: 5 of 5.
    assert (first.points, first.score) == ((True, True, True, True, True), 5)
    assert first.evidence == "cited in 3 of 20 answers across 2 engines"
    assert (first.subreddit, first.brand_mentioned, first.times_cited) == ("r/pakistan", False, 3)
    # Not recent, 1 engine, 1 answer, 5% of answers, new this week: 0 of 5.
    assert (second.score, second.brand_mentioned, second.title) == (0, True, "audit firm gulberg")
    assert second.evidence == "cited in 1 of 20 answers across 1 engine"


def test_only_cited_communities_are_listed() -> None:
    """FT-72."""
    p = uuid4()
    found = threads(window([
        run(p, (T1, "https://www.reddit.com/r/pakistan/comments/cc3/x/")),
        run(uuid4(), (T2, "https://www.reddit.com/r/lahore/")),  # A front page is not a thread.
    ]), NOW)  # fmt: skip
    assert [(c.name, c.citations, c.threads) for c in communities(found)] == [
        ("r/pakistan", 2, 2), ("r/lahore", 1, 1),
    ]  # fmt: skip


def test_no_threads() -> None:
    assert threads(window([]), NOW) == []
    assert threads(window([run(uuid4(), ("https://example.com/",))]), NOW) == []
