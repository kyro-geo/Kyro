"""Settings: Profile, and Security & data (FR-10.1, FR-10.9, FR-10.19)."""

import json
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from kyro_api.profile import device_of
from seed import create_user
from test_brands_api import code, token

Connection = psycopg.Connection[Any]
CHROME = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/143.0.0.0 Safari/537.36"
)
IPHONE = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1"
)


def account(db: Connection) -> UUID:
    user = create_user(db)
    db.execute("update auth.users set confirmed_at = now() where id = %s", (user,))
    return user


def session(db: Connection, user: UUID, agent: str = CHROME, **columns: Any) -> UUID:
    session_id = uuid4()
    db.execute(
        "insert into auth.sessions (id, user_id, user_agent, not_after) values (%s, %s, %s, %s)",
        (session_id, user, agent, columns.get("not_after")),
    )
    return session_id


def headers(user: UUID, session_id: UUID | None) -> dict[str, str]:
    claims = {"session_id": str(session_id)} if session_id else {}
    return {"Authorization": f"Bearer {token(user, **claims)}"}


def test_the_profile_starts_empty_and_in_dollars(api: TestClient, db: Connection) -> None:
    user = account(db)
    profile = api.get("/api/account/profile", headers=headers(user, None)).json()
    assert profile == {
        "email": f"{user}@example.test", "display_name": None, "company": None,
        "country": None, "timezone": "UTC", "language": "en", "currency": "USD",
        "terms_accepted": True,
        "needs_human_check": True,
    }  # fmt: skip


def test_a_profile_change_saves_only_what_was_sent(api: TestClient, db: Connection) -> None:
    user = account(db)
    auth = headers(user, None)
    change = {"display_name": " Sana Malik ", "country": "PK", "timezone": "Asia/Karachi"}
    profile = api.patch("/api/account/profile", json=change, headers=auth).json()
    assert (profile["display_name"], profile["currency"]) == ("Sana Malik", "PKR")
    profile = api.patch(
        "/api/account/profile", json={"company": "", "language": "ur_latn"}, headers=auth
    ).json()
    assert (profile["display_name"], profile["company"], profile["language"]) == (
        "Sana Malik", None, "ur_latn",
    )  # fmt: skip
    assert profile["timezone"] == "Asia/Karachi"


@pytest.mark.parametrize(
    "change",
    [
        {"timezone": "Mars/Olympus"},
        {"timezone": None},
        {"language": "fr"},
        {"country": "pk"},
        {"display_name": "x" * 201},
        {"email": "new@example.test"},  # Email changes go through the sign-in service.
    ],
)
def test_a_bad_profile_change_is_refused(
    api: TestClient, db: Connection, change: dict[str, Any]
) -> None:
    user = account(db)
    response = api.patch("/api/account/profile", json=change, headers=headers(user, None))
    assert response.status_code == 422


def test_settings_need_a_login(api: TestClient) -> None:
    for path in ("/api/account/profile", "/api/account/security"):
        assert code(api.get(path)) == (401, "not_signed_in")


def test_a_profile_is_only_ever_the_callers(api: TestClient, db: Connection) -> None:
    one, other = account(db), account(db)
    api.patch("/api/account/profile", json={"company": "Mine"}, headers=headers(one, None))
    assert api.get("/api/account/profile", headers=headers(other, None)).json()["company"] is None


@pytest.mark.parametrize(
    ("agent", "device"),
    [
        (CHROME, "Chrome on Windows"),
        (IPHONE, "Safari on iPhone"),
        (
            "Mozilla/5.0 (X11; Linux x86_64; rv:140.0) Gecko/20100101 Firefox/140.0",
            "Firefox on Linux",
        ),
        (None, "Unknown device"),
        ("<script>", "Unknown device"),
    ],
)
def test_a_device_has_a_short_name(agent: str | None, device: str) -> None:
    assert device_of(agent) == device


def test_security_lists_sessions_methods_and_activity(api: TestClient, db: Connection) -> None:
    user = account(db)
    here = session(db, user)
    session(db, user, IPHONE)
    session(db, user, not_after=datetime.now(UTC) - timedelta(minutes=1))  # Ended.
    db.execute(
        "insert into auth.identities (provider_id, user_id, identity_data, provider) "
        "values (%s, %s, %s, 'email'), ('4711', %s, %s, 'github')",
        (str(user), user, json.dumps({"email": f"{user}@example.test"}), user, "{}"),
    )
    for action, traits in (
        ("user_signedup", {}),
        ("login", {"provider": "github"}),
        ("token_refreshed", {}),
    ):
        payload = {"actor_id": str(user), "action": action, "traits": traits}
        db.execute(
            "insert into auth.audit_log_entries (id, payload, created_at) values (%s, %s, now())",
            (uuid4(), json.dumps(payload)),
        )
    other = account(db)
    session(db, other)
    stranger = {"actor_id": str(other), "action": "login", "traits": {"provider": "google"}}
    old = {"actor_id": str(user), "action": "logout", "traits": {}}
    for payload, age in ((stranger, "0 days"), (old, "91 days")):
        db.execute(
            "insert into auth.audit_log_entries (id, payload, created_at) "
            "values (%s, %s, now() - %s::interval)",
            (uuid4(), json.dumps(payload), age),
        )
    security = api.get("/api/account/security", headers=headers(user, here)).json()
    assert security["has_password"] is True
    assert security["sign_in_methods"][0]["email"] == f"{user}@example.test"
    assert [m["provider"] for m in security["sign_in_methods"]] == ["email", "github"]
    assert sorted((s["device"], s["current"]) for s in security["sessions"]) == [
        ("Chrome on Windows", True), ("Safari on iPhone", False),
    ]  # fmt: skip
    assert sorted(a["event"] for a in security["activity"]) == [
        "Account created", "Signed in with GitHub",
    ]  # fmt: skip
    assert "ip" not in json.dumps(security)


def test_an_ended_session_is_refused_at_once(api: TestClient, db: Connection) -> None:
    """FR-10.1: signing out a device ends its access token too, not only its refresh token."""
    user = account(db)
    here, phone = session(db, user), session(db, user, IPHONE)
    auth = headers(user, here)
    assert api.delete(f"/api/account/sessions/{phone}", headers=auth).json() == {"ended": 1}
    assert code(api.get("/api/account/profile", headers=headers(user, phone))) == (
        401, "session_expired",
    )  # fmt: skip
    assert api.get("/api/account/profile", headers=auth).status_code == 200
    assert code(api.delete(f"/api/account/sessions/{phone}", headers=auth)) == (404, "not_found")


def test_a_session_of_another_account_cannot_be_ended(api: TestClient, db: Connection) -> None:
    user, other = account(db), account(db)
    theirs = session(db, other)
    response = api.delete(
        f"/api/account/sessions/{theirs}", headers=headers(user, session(db, user))
    )
    assert code(response) == (404, "not_found")
    assert api.get("/api/account/profile", headers=headers(other, theirs)).status_code == 200


def test_sign_out_everywhere_keeps_only_this_session(api: TestClient, db: Connection) -> None:
    user = account(db)
    here = session(db, user)
    others = [session(db, user, IPHONE) for _ in range(2)]
    stranger = account(db)
    theirs = session(db, stranger)
    auth = headers(user, here)
    assert api.post("/api/account/sessions/end-others", headers=auth).json() == {"ended": 2}
    for gone in others:
        assert code(api.get("/api/account/profile", headers=headers(user, gone)))[0] == 401
    assert api.get("/api/account/profile", headers=auth).status_code == 200
    assert api.get("/api/account/profile", headers=headers(stranger, theirs)).status_code == 200


def test_a_token_whose_session_expired_is_refused(api: TestClient, db: Connection) -> None:
    user = account(db)
    old = session(db, user, not_after=datetime.now(UTC) - timedelta(seconds=1))
    assert code(api.get("/api/account/profile", headers=headers(user, old))) == (
        401, "session_expired",
    )  # fmt: skip


def test_sign_out_everywhere_needs_a_session(api: TestClient, db: Connection) -> None:
    user = account(db)
    response = api.post("/api/account/sessions/end-others", headers=headers(user, None))
    assert code(response) == (409, "no_session")


def test_ending_this_session_signs_this_token_out(api: TestClient, db: Connection) -> None:
    user = account(db)
    here = session(db, user)
    auth = headers(user, here)
    assert api.delete(f"/api/account/sessions/{here}", headers=auth).status_code == 200
    assert code(api.post("/api/account/sessions/end-others", headers=auth)) == (
        401, "session_expired",
    )  # fmt: skip


def test_a_session_claim_that_is_not_an_id_is_refused(api: TestClient, db: Connection) -> None:
    user = account(db)
    bad = {"Authorization": f"Bearer {token(user, session_id='not-a-uuid')}"}
    assert code(api.get("/api/account/profile", headers=bad)) == (401, "session_expired")
