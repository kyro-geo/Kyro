"""Which GA4 sessions are AI visits, and which days an import reads (D-052)."""

from datetime import date

import pytest
from kyro_api.google.importer import is_ai_referral, window
from kyro_api.settings import Settings

DOMAINS = Settings(_env_file=None).ai_referrer_domains


@pytest.mark.parametrize(
    ("channel", "source", "expected"),
    [
        ("AI Assistant", "anything", True),
        ("Referral", "chatgpt.com", True),
        ("Referral", "www.perplexity.ai", True),
        ("Referral", "https://gemini.google.com/app", True),
        ("Referral", "CLAUDE.AI", True),
        ("Referral", "copilot.microsoft.com", True),
        ("Organic Search", "google", False),
        ("Referral", "notchatgpt.com", False),
        ("Referral", "chatgpt.com.evil.example", False),
        ("Referral", "google.com", False),
        ("Direct", "(direct)", False),
    ],
)
def test_ai_visits(channel: str, source: str, expected: bool) -> None:
    assert is_ai_referral(channel, source, DOMAINS) is expected


@pytest.mark.parametrize(
    ("through", "start", "end"),
    [
        (None, date(2026, 9, 19), date(2026, 12, 17)),
        (date(2026, 12, 15), date(2026, 12, 11), date(2026, 12, 17)),
        (date(2026, 12, 17), date(2026, 12, 13), date(2026, 12, 17)),
        (date(2026, 1, 1), date(2026, 9, 19), date(2026, 12, 17)),  # Never more than 90 days.
        (date(2026, 12, 25), date(2026, 12, 13), date(2026, 12, 17)),  # A clock that went back.
    ],
)
def test_window(through: date | None, start: date, end: date) -> None:
    assert window(through, date(2026, 12, 18), Settings(_env_file=None)) == (start, end)
