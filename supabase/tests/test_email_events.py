"""Resend bounces and complaints (Section 8, D-083): signed, applied once, no address stored."""

import base64
import hashlib
import hmac
import json
import time
from collections.abc import Iterator
from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from kyro_api import email_events
from kyro_api.billing import webhooks
from kyro_api.settings import Settings
from pydantic import SecretStr
from seed import create_user

Connection = psycopg.Connection[Any]
KEY = b"resend-test-signing-key-32-bytes"
SECRET = "whsec_" + base64.b64encode(KEY).decode()


@pytest.fixture
def client(api: TestClient, settings: Settings, database_url: str) -> Iterator[TestClient]:
    settings.resend_webhook_secret = SecretStr(SECRET)

    def connect() -> Iterator[Connection]:
        with psycopg.connect(database_url, autocommit=True) as connection:
            yield connection

    api.app.dependency_overrides[webhooks.connector] = lambda: connect  # type: ignore[attr-defined]
    yield api


def sent_email(db: Connection) -> tuple[UUID, str]:
    user, message = create_user(db), f"re_{uuid4().hex}"
    db.execute(
        "insert into email_log (user_id, kind, idempotency_key, ref, status, provider_message_id) "
        "values (%s, 'receipt', %s, %s, 'sent', %s)",
        (user, f"receipt:{message}", f"in_{uuid4().hex[:10]}", message),
    )
    return user, message


def event(kind: str, message: str, bounce: str | None = None) -> bytes:
    data: dict[str, Any] = {"email_id": message, "to": ["someone@example.test"],
                            "subject": "Payment received"}  # fmt: skip
    if bounce:
        data["bounce"] = {"type": bounce, "subType": "General", "message": "x"}
    return json.dumps({"type": kind, "created_at": "2026-12-23T00:00:00Z", "data": data}).encode()


def headers(raw: bytes, message_id: str | None = None, at: int | None = None,
            key: bytes = KEY) -> dict[str, str]:  # fmt: skip
    message_id = message_id or f"msg_{uuid4().hex}"
    at = at or int(time.time())
    signed = f"{message_id}.{at}.".encode() + raw
    signature = base64.b64encode(hmac.new(key, signed, hashlib.sha256).digest()).decode()
    return {"svix-id": message_id, "svix-timestamp": str(at),
            "svix-signature": f"v1,bm90LWl0 v1,{signature}",  # Any one of the list may match.
            "content-type": "application/json"}  # fmt: skip


def mark(db: Connection, user: UUID) -> tuple[Any, ...] | None:
    return db.execute(
        "select undeliverable from notification_preferences where user_id = %s", (user,)
    ).fetchone()


def test_a_permanent_bounce_stops_mail_once_and_stores_no_address(
    client: TestClient, db: Connection
) -> None:
    user, message = sent_email(db)
    raw = event("email.bounced", message, "Permanent")
    sent = headers(raw)
    first = client.post("/api/webhooks/resend", content=raw, headers=sent)
    assert (first.status_code, first.json()["outcome"]) == (200, "processed")
    again = client.post("/api/webhooks/resend", content=raw, headers=sent)  # A retry: same svix-id.
    assert again.json()["outcome"] == "duplicate"
    assert mark(db, user) == ("bounced",)
    status = db.execute(
        "select status from email_log where provider_message_id = %s", (message,)
    ).fetchone()
    assert status == ("bounced",)
    stored = db.execute(
        "select payload::text from webhook_events where provider = 'resend' and event_id = %s",
        (sent["svix-id"],),
    ).fetchone()
    assert stored == (None,)  # Cleared once processed; and it never held the address.


def test_a_complaint_marks_the_address_and_a_temporary_bounce_does_not(
    client: TestClient, db: Connection
) -> None:
    user, message = sent_email(db)
    raw = event("email.bounced", message, "Transient")
    assert (
        client.post("/api/webhooks/resend", content=raw, headers=headers(raw)).json()["outcome"]
        == "ignored"
    )
    assert mark(db, user) is None
    raw = event("email.complained", message)
    client.post("/api/webhooks/resend", content=raw, headers=headers(raw))
    assert mark(db, user) == ("complained",)


def test_the_summary_keeps_no_address_or_subject() -> None:
    data = json.loads(event("email.bounced", "re_1", "Permanent"))["data"]
    summary = email_events._summary("email.bounced", data)
    assert summary == {"email_id": "re_1", "bounce_type": "Permanent", "kind": "bounced"}
    assert "example.test" not in json.dumps(summary)


@pytest.mark.parametrize("case", ["unsigned", "other_key", "old", "altered"])
def test_an_unsigned_old_or_altered_event_changes_nothing(
    client: TestClient, db: Connection, case: str
) -> None:
    user, message = sent_email(db)
    raw = event("email.complained", message)
    sent = {
        "unsigned": {"content-type": "application/json"},
        "other_key": headers(raw, key=b"another-key"),
        "old": headers(raw, at=int(time.time()) - 301),
        "altered": headers(raw),
    }[case]
    body = raw.replace(b"complained", b"delivered") if case == "altered" else raw
    answer = client.post("/api/webhooks/resend", content=body, headers=sent)
    assert (answer.status_code, answer.json()["code"]) == (400, "invalid")
    assert mark(db, user) is None


def test_without_a_secret_it_asks_resend_to_retry(
    client: TestClient, settings: Settings, db: Connection
) -> None:
    settings.resend_webhook_secret = SecretStr("")
    _, message = sent_email(db)
    raw = event("email.complained", message)
    answer = client.post("/api/webhooks/resend", content=raw, headers=headers(raw))
    assert answer.status_code == 503


def test_an_unknown_email_or_event_is_ignored(client: TestClient) -> None:
    raw = event("email.complained", "re_unknown")
    assert (
        client.post("/api/webhooks/resend", content=raw, headers=headers(raw)).json()["outcome"]
        == "ignored"
    )
    raw = event("email.delivered", "re_unknown")
    assert (
        client.post("/api/webhooks/resend", content=raw, headers=headers(raw)).json()["outcome"]
        == "ignored"
    )


def test_a_late_bounce_for_an_old_address_does_not_mark_the_new_one(
    client: TestClient, db: Connection
) -> None:
    user, message = sent_email(db)
    db.execute("update email_log set sent_at = now() - interval '2 days' "
               "where provider_message_id = %s", (message,))  # fmt: skip
    db.execute("update auth.users set email = %s where id = %s", (f"n-{user}@example.test", user))
    raw = event("email.complained", message)
    assert (
        client.post("/api/webhooks/resend", content=raw, headers=headers(raw)).json()["outcome"]
        == "ignored"
    )
    assert mark(db, user) == (None,)  # The row exists (address change), with no mark.


def test_a_broken_secret_asks_for_a_retry_and_a_bad_header_is_refused(
    client: TestClient, settings: Settings, db: Connection
) -> None:
    _, message = sent_email(db)
    raw = event("email.complained", message)
    settings.resend_webhook_secret = SecretStr("whsec_not base64!")
    assert client.post("/api/webhooks/resend", content=raw, headers=headers(raw)).status_code == 503
    settings.resend_webhook_secret = SecretStr(SECRET)
    bad = headers(raw) | {"svix-signature": "v1"}
    assert client.post("/api/webhooks/resend", content=raw, headers=bad).status_code == 400
    big = b"{" + b" " * (email_events.MAX_BODY_BYTES + 1) + b"}"
    assert client.post("/api/webhooks/resend", content=big, headers=headers(big)).status_code == 400
