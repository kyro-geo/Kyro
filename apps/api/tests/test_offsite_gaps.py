"""Source kinds and the citation gap rule (FR-7.1, FR-3.4, FT-21, D-090)."""

from datetime import UTC, date, datetime
from uuid import UUID, uuid4

import pytest
from kyro_api.offsite.answers import Answer, Citation, Window
from kyro_api.offsite.gaps import gaps
from kyro_api.offsite.sources import classify, domain_of

WEEK = date(2026, 12, 14)


@pytest.mark.parametrize(
    ("url", "kind", "key"),
    [
        ("https://www.reddit.com/r/lahore/comments/abc123/audit_firm/", "reddit",
         "/r/lahore/comments/abc123/audit_firm"),
        ("https://old.reddit.com/r/pakistan/", "forum", "reddit.com"),
        ("https://www.quora.com/What-is-FBR", "forum", "quora.com"),
        ("https://www.youtube.com/watch?v=x", "video", "youtube.com"),
        ("https://maps.google.com/?cid=1", "review", "maps.google.com"),
        ("https://www.google.com/maps/place/x", "review", "google.com"),
        ("https://www.google.com/search?q=x", "other", "google.com"),
        ("https://www.yellowpages.com.pk/lahore", "directory", "yellowpages.com.pk"),
        ("https://lahore-business-directory.example/firms", "directory",
         "lahore-business-directory.example"),
        ("https://www.brecorder.com/news/1", "media", "brecorder.com"),
        ("https://dailytimes.example/x", "media", "dailytimes.example"),
        ("https://www.fbr.gov.pk/active-taxpayer", "other", "fbr.gov.pk"),
        ("https://lta.example/services", "other", "lta.example"),
    ],
)  # fmt: skip
def test_kinds(url: str, kind: str, key: str) -> None:
    cited = classify(url)
    assert (cited.kind, cited.key) == (kind, key)


def test_reddit_thread_names_its_community() -> None:
    assert classify("https://reddit.com/r/Lahore/comments/a1/x/").subreddit == "r/lahore"
    assert domain_of("https://M.Example.COM./x") == "example.com"


def run(
    prompt: UUID,
    *,
    brand: bool = False,
    others: tuple[str, ...] = ("Rival",),
    urls: tuple[str, ...] = (),
    engine: str = "chatgpt",
    week: date = WEEK,
) -> Answer:
    return Answer(
        run_id=uuid4(), prompt_id=prompt, question=f"question {prompt}", engine=engine, week=week,
        answered_at=datetime(2026, 12, 15, tzinfo=UTC), names_brand=brand, others=others,
        citations=tuple(Citation(u, None, domain_of(u), False) for u in urls),
    )  # fmt: skip


def window(*found: Answer) -> Window:
    weeks = tuple(sorted({a.week for a in found}, reverse=True))
    return Window(weeks, found, "zafar.example", frozenset({"lta.example"}))


DIRECTORY = "https://icap-directory.example/firms/lahore"
MEDIA = "https://www.brecorder.com/news/tax-guide"


def test_a_gap_is_cited_for_others_and_never_with_the_brand() -> None:
    p1, p2, p3, p4 = uuid4(), uuid4(), uuid4(), uuid4()
    found = gaps(window(
        run(p1, urls=(DIRECTORY, MEDIA, "https://lta.example/x", "https://zafar.example/y")),
        run(p2, urls=(DIRECTORY, DIRECTORY), engine="perplexity", others=("Rival", "Other")),
        run(p3, urls=(DIRECTORY,), engine="perplexity"),
        # Cited where the brand is named: not a gap, whatever else cites it.
        run(p4, brand=True, urls=("https://www.youtube.com/watch?v=1",)),
        run(p1, urls=("https://www.youtube.com/watch?v=2",)),
        # No business named: nothing to be cited "instead".
        run(p4, others=(), urls=("https://www.trustpilot.com/review/x",)),
        # An older week is not read for gaps.
        run(p1, urls=("https://www.yelp.com/biz/x",), week=date(2026, 12, 7)),
    ))  # fmt: skip
    assert [(g.key, g.kind, g.priority) for g in found] == [
        ("icap-directory.example", "directory", "high"),
        ("brecorder.com", "media", "low"),
    ]
    top = found[0]
    assert (len(top.prompt_ids), top.engines) == (3, ("chatgpt", "perplexity"))
    assert top.cited_for == ("Rival", "Other")
    assert len(top.run_ids) == 3  # A source cited twice in one answer counts once.


def test_priority_rule() -> None:
    one_engine = [run(uuid4(), urls=(DIRECTORY,)) for _ in range(4)]
    assert gaps(window(*one_engine))[0].priority == "medium"
    assert gaps(window(*one_engine[:3]))[0].priority == "low"


def test_no_answers_no_gaps() -> None:
    empty = window()
    assert (gaps(empty), empty.data_as_of) == ([], None)
