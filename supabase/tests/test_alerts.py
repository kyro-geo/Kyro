"""Alert emails: a score change beyond its band (FR-2.5, BR-10, FT-12) and usage near a monthly
limit (FR-10.18, D-098). Each is queued once and composed from the stored records at send time."""

from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from kyro_api import alerts, credits, mail
from kyro_api.entitlements import load
from kyro_api.notifications import unsubscribe_token
from kyro_api.settings import Settings
from pydantic import SecretStr
from test_weekly_email import owner, score

Connection = psycopg.Connection[Any]
KEY = "test-email-token-key"
WEEK = date(2026, 12, 7)  # A Monday.
AFTER = datetime(2026, 12, 15, 12, tzinfo=UTC)  # The week of 7 December has ended in Karachi.


@pytest.fixture(autouse=True)
def signing_key(settings: Settings) -> None:
    settings.email_token_key = SecretStr(KEY)


def queued(db: Connection, user: UUID, kind: str) -> list[str]:
    rows = db.execute(
        "select ref from email_log where user_id = %s and kind = %s", (user, kind)
    ).fetchall()
    return [r for (r,) in rows]


def message(db: Connection, settings: Settings, user: UUID, kind: str, ref: str) -> Any:
    row = {"user_id": user, "kind": kind, "ref": ref, "created_at": AFTER}
    return mail.compose(db, row, settings)


def test_a_change_inside_the_band_sends_nothing(db: Connection) -> None:
    user, _, brand = owner(db)
    score(db, brand, "chatgpt", WEEK - timedelta(days=7), 30, 20, 41)
    score(db, brand, "chatgpt", WEEK, 38, 27, 50)  # Bands overlap: noise (BR-10).
    alerts.queue_score_alerts(db, now=AFTER)
    assert queued(db, user, "score_change") == []


def test_a_change_beyond_the_band_sends_one_email_after_the_week_ends(
    db: Connection, settings: Settings
) -> None:
    user, _, brand = owner(db)
    score(db, brand, "chatgpt", WEEK - timedelta(days=7), 20, 12, 30)
    score(db, brand, "chatgpt", WEEK, 55, 44, 66, model="m-2")
    score(db, brand, "gemini", WEEK - timedelta(days=7), 40, 30, 50)
    score(db, brand, "gemini", WEEK, 42, 32, 52)  # Noise: not listed.

    # Sunday evening in Karachi: the week can still move.
    alerts.queue_score_alerts(db, now=datetime(2026, 12, 13, 15, tzinfo=UTC))
    assert queued(db, user, "score_change") == []
    for _ in range(2):  # Hourly: queued once.
        alerts.queue_score_alerts(db, now=AFTER)
    ref = f"{brand}:{WEEK.isoformat()}"
    assert queued(db, user, "score_change") == [ref]

    sent = message(db, settings, user, "score_change", ref)
    assert sent.subject == "Your AI visibility changed: Zed Shop"
    assert "ChatGPT: up from 20 (band 12-30) to 55 (band 44-66)" in sent.text
    assert "Gemini" not in sent.text
    assert "model changed this week (m-1 to m-2)" in sent.text
    assert "not a cause" in sent.text
    assert unsubscribe_token(KEY, user, "alert_real_change") in sent.text


def test_engines_off_the_plan_and_a_switched_off_alert_send_nothing(
    db: Connection, settings: Settings
) -> None:
    user, _, brand = owner(db)  # Starter: no Claude.
    score(db, brand, "claude", WEEK - timedelta(days=7), 20, 12, 30)
    score(db, brand, "claude", WEEK, 60, 50, 70)
    alerts.queue_score_alerts(db, now=AFTER)
    assert queued(db, user, "score_change") == []

    score(db, brand, "chatgpt", WEEK - timedelta(days=7), 20, 12, 30)
    score(db, brand, "chatgpt", WEEK, 60, 50, 70)
    alerts.queue_score_alerts(db, now=AFTER)
    ref = f"{brand}:{WEEK.isoformat()}"
    db.execute(
        "insert into notification_preferences (user_id, alert_real_change) values (%s, false)",
        (user,),
    )
    assert message(db, settings, user, "score_change", ref) is None


def use_credits(db: Connection, user: UUID, brand: UUID, rewrites: int) -> None:
    """Spends credits through the ledger: a section rewrite costs 2."""
    held = credits.reserve(db, load(db, user), brand_id=brand, action="rewrite_section",
                           quantity=rewrites, key=uuid4().hex)  # fmt: skip
    with db.transaction():
        credits.charge(db, held.id)


def test_usage_near_the_limit_sends_one_email_per_cycle(
    api: TestClient, db: Connection, settings: Settings
) -> None:
    user, _, brand = owner(db)  # Starter: 20 credits a month.
    assert alerts.queue_usage_alerts(db) == 0  # Grants the month's credits; nothing used.
    use_credits(db, user, brand, 7)
    assert alerts.queue_usage_alerts(db) == 0  # 14 of 20.
    use_credits(db, user, brand, 1)
    alerts.queue_usage_alerts(db)
    alerts.queue_usage_alerts(db)
    refs = queued(db, user, "usage_limit")
    assert len(refs) == 1 and refs[0].startswith("credits:")

    sent = message(db, settings, user, "usage_limit", refs[0])
    assert sent.subject == "You have used 16 of 20 monthly credits"
    assert "Measuring never uses credits" in sent.text
    assert unsubscribe_token(KEY, user, "alert_usage_limit") in sent.text
    # A key from another cycle is stale: nothing is sent.
    assert message(db, settings, user, "usage_limit", "credits:2020-01-01") is None


def test_free_accounts_get_no_usage_alert(db: Connection) -> None:
    user, _, _ = owner(db, plan=None)
    alerts.queue_usage_alerts(db)
    assert queued(db, user, "usage_limit") == []
