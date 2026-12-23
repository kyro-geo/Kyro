"""Weekly changes between the last two citation sets (FR-7.9, FT-90)."""

from datetime import UTC, date, datetime, timedelta
from uuid import uuid4

from kyro_api.offsite.answers import Answer, Citation, Window
from kyro_api.offsite.progress import changes
from kyro_api.offsite.sources import domain_of

WEEK = date(2026, 12, 14)
BEFORE = WEEK - timedelta(weeks=1)
THREAD = "https://www.reddit.com/r/pakistan/comments/a1/sales_tax_registration/"


def answer(week: date, *urls: str) -> Answer:
    return Answer(
        run_id=uuid4(), prompt_id=uuid4(), question="q", engine="chatgpt", week=week,
        answered_at=datetime.combine(week, datetime.min.time(), UTC), names_brand=False,
        others=(), citations=tuple(Citation(u, None, domain_of(u), False) for u in urls),
    )  # fmt: skip


def test_new_and_lost_match_the_two_weekly_sets() -> None:
    window = Window((WEEK, BEFORE), (
        answer(WEEK, THREAD, "https://lahore-business-directory.example/firms",
               "https://www.dawn.com/news/1", "https://shop.example/"),
        answer(BEFORE, "https://www.dawn.com/news/2",
               "https://www.reddit.com/r/lahore/comments/b2/audit_fees/"),
    ), "zafar.example", frozenset())  # fmt: skip
    found = changes(window)
    assert (found.week, found.previous_week) == (WEEK, BEFORE)
    assert [(c.kind, c.key) for c in found.new] == [
        ("reddit", "/r/pakistan/comments/a1/sales_tax_registration"),
        ("directory", "lahore-business-directory.example"),
    ]
    assert [(c.kind, c.key) for c in found.lost] == [
        ("reddit", "/r/lahore/comments/b2/audit_fees"),
    ]


def test_with_one_week_changes_wait_for_the_second() -> None:
    found = changes(Window((WEEK,), (answer(WEEK, THREAD),), "zafar.example", frozenset()))
    assert (found.previous_week, found.new, found.lost) == (None, [], [])
