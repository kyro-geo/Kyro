"""The monthly report email (FR-8.3, FR-10.18, D-122): once per brand and month, only for a month
with a measurement, under the plan and the owner's switch."""

from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID

import psycopg
import pytest
from fastapi.testclient import TestClient
from kyro_api import mail, monthly
from kyro_api.notifications import unsubscribe_token
from kyro_api.settings import Settings
from pydantic import SecretStr
from test_weekly_email import owner, score

Connection = psycopg.Connection[Any]
KEY = "test-email-token-key"
DUE = datetime(2027, 1, 1, 4, tzinfo=UTC)  # 09:00 in Karachi.
DECEMBER = date(2026, 12, 7)


@pytest.fixture(autouse=True)
def signing_key(settings: Settings) -> None:
    settings.email_token_key = SecretStr(KEY)


def queued(db: Connection, user: UUID) -> list[str]:
    rows = db.execute(
        "select ref from email_log where user_id = %s and kind = 'monthly_report'", (user,)
    ).fetchall()
    return [r for (r,) in rows]


def message(db: Connection, settings: Settings, user: UUID, ref: str) -> Any:
    row = {"user_id": user, "kind": "monthly_report", "ref": ref, "created_at": DUE}
    return mail.compose(db, row, settings)


@pytest.mark.parametrize(("now", "month"), [
    (datetime(2027, 1, 1, 2, 59, tzinfo=UTC), None),  # 07:59 in Karachi.
    (datetime(2027, 1, 1, 3, tzinfo=UTC), date(2026, 12, 1)),
    (datetime(2027, 1, 3, 2, 59, tzinfo=UTC), date(2026, 12, 1)),
    (datetime(2027, 1, 3, 3, tzinfo=UTC), None),
    (datetime(2027, 3, 1, 5, tzinfo=UTC), date(2027, 2, 1)),
])  # fmt: skip
def test_it_is_due_on_the_first_from_eight_local_time(now: datetime, month: date | None) -> None:
    assert monthly.due_month(now, "Asia/Karachi") == month


def test_one_email_for_each_brand_and_month(db: Connection, settings: Settings) -> None:
    user, email, brand = owner(db)
    score(db, brand, "chatgpt", DECEMBER, 40, 30, 50)
    monthly.queue_monthly(db, now=DUE)
    monthly.queue_monthly(db, now=DUE + timedelta(hours=1))
    assert queued(db, user) == [f"{brand}:2026-12-01"]

    made = message(db, settings, user, queued(db, user)[0])
    assert (made.to, made.subject) == (email, "Zed Shop: your monthly report")
    assert f"/report?brand={brand}\n" in made.text and "December 2026" in made.text
    body = made.text.partition("\n--\n")[0].replace(str(brand), "")  # Without the random ids.
    assert "white_label" not in body and "40" not in body  # No score in the email.
    token = unsubscribe_token(KEY, user, "pdf_report")
    assert f"/unsubscribe?token={token}" in made.text
    assert dict(made.headers)["List-Unsubscribe-Post"] == "List-Unsubscribe=One-Click"


def test_agency_gets_the_white_label_link(db: Connection, settings: Settings) -> None:
    user, _, brand = owner(db, "agency")
    score(db, brand, "chatgpt", DECEMBER, 40, 30, 50)
    made = message(db, settings, user, f"{brand}:2026-12-01")
    assert f"/report?brand={brand}&white_label=1" in made.text


def test_nothing_without_a_measurement_a_plan_or_the_switch(
    db: Connection, settings: Settings
) -> None:
    unmeasured, _, old = owner(db)
    score(db, old, "chatgpt", date(2026, 11, 23), 40, 30, 50)
    free, _, free_brand = owner(db, None)
    score(db, free_brand, "gemini", DECEMBER, 40, 30, 50)
    off, _, off_brand = owner(db)
    score(db, off_brand, "chatgpt", DECEMBER, 40, 30, 50)
    db.execute(
        "insert into notification_preferences (user_id, pdf_report) values (%s, false) "
        "on conflict (user_id) do update set pdf_report = false",
        (off,),
    )
    monthly.queue_monthly(db, now=DUE)
    assert queued(db, unmeasured) == queued(db, free) == queued(db, off) == []
    # The switch turned off after the email was queued: nothing is sent.
    assert message(db, settings, off, f"{off_brand}:2026-12-01") is None
    # Another account's brand is never named.
    assert message(db, settings, unmeasured, f"{off_brand}:2026-12-01") is None


def test_the_link_turns_off_only_the_monthly_report(api: TestClient, db: Connection) -> None:
    user, _, _ = owner(db)
    token = unsubscribe_token(KEY, user, "pdf_report")
    assert api.post("/api/email/unsubscribe", json={"token": token}).status_code == 200
    row = db.execute(
        "select pdf_report, weekly_email from notification_preferences where user_id = %s", (user,)
    ).fetchone()
    assert row == (False, True)
