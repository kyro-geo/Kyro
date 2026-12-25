"""Settings > Notifications and one-click unsubscribe (FR-10.18, API-52, FT-118, D-083)."""

from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from kyro_api.notifications import read_token, unsubscribe_token
from kyro_api.settings import Settings
from pydantic import SecretStr
from seed import create_user
from test_account_api import subscribe
from test_brands_api import code, token

Connection = psycopg.Connection[Any]
KEY = "test-email-token-key"


@pytest.fixture(autouse=True)
def signing_key(settings: Settings) -> None:
    settings.email_token_key = SecretStr(KEY)


def account(db: Connection, plan: str | None = None) -> tuple[UUID, dict[str, str]]:
    user = create_user(db)
    db.execute("update auth.users set confirmed_at = now() where id = %s", (user,))
    if plan:
        subscribe(db, user, plan)
    return user, {"Authorization": f"Bearer {token(user)}"}


def prefs(body: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {p["id"]: p for p in body["preferences"]}


def test_everything_is_on_until_changed_and_billing_stays_on(
    api: TestClient, db: Connection
) -> None:
    _, auth = account(db, "starter")
    body = api.get("/api/account/notifications", headers=auth).json()
    shown = prefs(body)
    assert all(p["on"] for p in shown.values())
    assert body["billing_always_on"] is True and body["undeliverable"] is None
    # Built emails are offered; the others are listed, not offered as switches (D-080, D-096).
    assert [p for p, v in shown.items() if v["available"]] == [
        "weekly_email",
        "pdf_report",
        "alert_real_change",
        "alert_new_competitor_page",
        "alert_usage_limit",
    ]
    assert shown["weekly_email"]["required_plan"] is None
    assert shown["alert_new_competitor_page"]["required_plan"] == "pro"


def test_free_sees_the_weekly_email_locked_and_cannot_turn_it_on(
    api: TestClient, db: Connection
) -> None:
    _, auth = account(db)
    body = api.get("/api/account/notifications", headers=auth).json()
    assert prefs(body)["weekly_email"]["required_plan"] == "starter"
    assert body["billing_always_on"] is False
    refused = api.put("/api/account/notifications", json={"weekly_email": True}, headers=auth)
    assert code(refused) == (402, "plan_required")
    assert refused.json()["detail"]["required_plan"] == "starter"
    # Turning off is always allowed.
    off = api.put("/api/account/notifications", json={"weekly_email": False}, headers=auth)
    assert off.status_code == 200 and prefs(off.json())["weekly_email"]["on"] is False


def test_a_change_saves_only_what_was_sent(api: TestClient, db: Connection) -> None:
    user, auth = account(db, "starter")
    api.put("/api/account/notifications", json={"weekly_email": False}, headers=auth)
    body = api.put("/api/account/notifications", json={"alert_usage_limit": False}, headers=auth)
    shown = prefs(body.json())
    assert (shown["weekly_email"]["on"], shown["alert_usage_limit"]["on"]) == (False, False)
    assert shown["alert_fix_verified"]["on"] is True
    row = db.execute(
        "select weekly_email, alert_usage_limit from notification_preferences where user_id = %s",
        (user,),
    ).fetchone()
    assert row == (False, False)


def test_unknown_fields_and_billing_cannot_be_sent(api: TestClient, db: Connection) -> None:
    _, auth = account(db, "starter")
    for body in ({"billing": False}, {"undeliverable": None}, {"weekly_email": "no"}):
        assert api.put("/api/account/notifications", json=body, headers=auth).status_code == 422


def test_notifications_need_a_login(api: TestClient) -> None:
    assert code(api.get("/api/account/notifications")) == (401, "not_signed_in")


def test_a_customer_cannot_mark_an_address_deliverable_again(db: Connection) -> None:
    """The column grants leave the undeliverable state to the server."""
    user, _ = account(db, "starter")
    db.execute(
        "insert into notification_preferences (user_id, undeliverable, undeliverable_at) "
        "values (%s, 'bounced', now())",
        (user,),
    )
    with db.transaction():
        db.execute("select set_config('request.jwt.claims', %s, true)", (f'{{"sub": "{user}"}}',))
        db.execute("set local role kyro_user")
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            db.execute(
                "update notification_preferences set undeliverable = null, undeliverable_at = null"
            )


def test_a_new_email_address_clears_the_bounce(db: Connection) -> None:
    """A confirmed email change may reach a working inbox, so sending may start again."""
    user, _ = account(db, "starter")
    db.execute(
        "insert into notification_preferences (user_id, undeliverable, undeliverable_at) "
        "values (%s, 'complained', now())",
        (user,),
    )
    db.execute("update auth.users set confirmed_at = now() where id = %s", (user,))
    row = db.execute(
        "select undeliverable from notification_preferences where user_id = %s", (user,)
    ).fetchone()
    assert row is not None and row[0] == "complained"
    db.execute("update auth.users set email = %s where id = %s", (f"new-{user}@example.test", user))
    row = db.execute(
        "select undeliverable, undeliverable_at from notification_preferences where user_id = %s",
        (user,),
    ).fetchone()
    assert row == (None, None)


# One-click unsubscribe -------------------------------------------------------------------------


def test_the_link_turns_the_weekly_email_off_without_signing_in(
    api: TestClient, db: Connection
) -> None:
    user, auth = account(db, "starter")
    link = unsubscribe_token(KEY, user, "weekly_email")
    for _ in range(2):  # Idempotent: a mail client may post twice.
        done = api.post("/api/email/unsubscribe", json={"token": link})
        assert done.status_code == 200 and done.json() == {"scope": "weekly_email"}
    shown = prefs(api.get("/api/account/notifications", headers=auth).json())
    assert shown["weekly_email"]["on"] is False
    assert shown["alert_fix_verified"]["on"] is True


def test_the_all_link_turns_every_switch_off(api: TestClient, db: Connection) -> None:
    user, auth = account(db, "starter")
    api.post("/api/email/unsubscribe", json={"token": unsubscribe_token(KEY, user, "all")})
    shown = prefs(api.get("/api/account/notifications", headers=auth).json())
    assert not any(p["on"] for p in shown.values())


def test_a_forged_or_altered_link_changes_nothing(api: TestClient, db: Connection) -> None:
    user, _ = account(db, "starter")
    other, _ = account(db, "starter")
    good = unsubscribe_token(KEY, user, "weekly_email")
    forged = [
        unsubscribe_token("another-key", user, "weekly_email"),
        good.replace(user.hex, other.hex),
        good.replace("weekly_email", "all"),
        good[:-2],
        "",
        "u1." + "x" * 300,
        good[:-1] + "é",  # Non-ASCII: refused, never a server error.
        good.replace(user.hex, user.hex.upper()),  # One spelling of the account only.
        good.replace(user.hex, str(user)),
    ]
    for bad in forged:
        assert code(api.post("/api/email/unsubscribe", json={"token": bad})) == (
            400,
            "invalid_link",
        )
    assert db.execute("select count(*) from notification_preferences where user_id = any(%s)",
                      ([user, other],)).fetchone() == (0,)  # fmt: skip


def test_without_a_key_no_link_is_accepted(
    api: TestClient, db: Connection, settings: Settings
) -> None:
    user, _ = account(db, "starter")
    good = unsubscribe_token(KEY, user, "weekly_email")
    settings.email_token_key = SecretStr("")
    # Not "invalid": the link is fine, the server is misconfigured (and logs it for the team).
    assert code(api.post("/api/email/unsubscribe", json={"token": good})) == (
        503,
        "unsubscribe_unavailable",
    )


def test_a_link_of_a_deleted_account_answers_the_same_and_stores_nothing(
    api: TestClient, db: Connection
) -> None:
    gone = uuid4()
    done = api.post("/api/email/unsubscribe", json={"token": unsubscribe_token(KEY, gone, "all")})
    assert done.status_code == 200
    assert db.execute(
        "select count(*) from notification_preferences where user_id = %s", (gone,)
    ).fetchone() == (0,)


def test_tokens_round_trip() -> None:
    user = uuid4()
    assert read_token(KEY, unsubscribe_token(KEY, user, "all")) == (user, "all")
    assert read_token("", unsubscribe_token(KEY, user, "all")) is None
    with pytest.raises(ValueError):
        unsubscribe_token("", user, "all")
