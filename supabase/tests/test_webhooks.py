"""Payment webhooks are applied exactly once (FR-10.5, FT-109, IT-07, D-074): the Phase 8 exit
check's replay and double-delivery tests. The handler here grants credits through the ledger, so
any second application would show in the balance."""

import hashlib
import hmac
import json
import threading
import time
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from kyro_api.billing import events, handlers
from kyro_api.settings import Settings
from pydantic import SecretStr
from seed import create_user

Connection = psycopg.Connection[Any]
SECRET = "whsec_test_only"  # noqa: S105 - not a real secret


def balance(db: Connection, user: UUID) -> int:
    row = db.execute("select private.available_credits(%s)", (user,)).fetchone()
    assert row is not None
    return int(row[0])


def grant_handler(calls: list[str], *, pause: float = 0.0, fail: bool = False) -> events.Handler:
    def handle(connection: Connection, event: events.Incoming) -> bool:
        calls.append(event.event_id)
        if event.type != "credits.bought":
            return False
        now = datetime.now(UTC)
        connection.execute(
            "select from private.grant_credits(%s, 'top_up', 10, %s, %s, %s)",
            (event.payload["user"], now, now + timedelta(days=365), f"test:{event.event_id}"),
        )
        time.sleep(pause)
        if fail:
            raise RuntimeError("Jo Example's card")  # The message must never be stored.
        return True

    return handle


def incoming(
    user: UUID, event_id: str | None = None, kind: str = "credits.bought"
) -> events.Incoming:
    return events.Incoming("stripe", event_id or f"evt_{uuid4().hex}", kind, False,
                           {"user": str(user)})  # fmt: skip


@pytest.fixture
def user(db: Connection) -> UUID:
    return create_user(db)


def test_an_event_is_applied_once_and_its_replay_changes_nothing(
    db: Connection, user: UUID
) -> None:
    calls: list[str] = []
    event = incoming(user)
    assert events.receive(db, event, grant_handler(calls)) == "processed"
    for _ in range(3):
        assert events.receive(db, event, grant_handler(calls)) == "duplicate"
    assert calls == [event.event_id]
    assert balance(db, user) == 10
    row = db.execute(
        "select status, attempts, payload, processed_at is not null from webhook_events "
        "where event_id = %s",
        (event.event_id,),
    ).fetchone()
    # The payload may hold personal data: cleared once processed.
    assert row == ("processed", 1, None, True)


def test_two_deliveries_at_the_same_moment_apply_once(database_url: str, db: Connection,
                                                      user: UUID) -> None:  # fmt: skip
    event = incoming(user)
    calls: list[str] = []
    outcomes: list[str] = []
    start = threading.Barrier(4)

    def deliver() -> None:
        with psycopg.connect(database_url, autocommit=True) as connection:
            start.wait()
            outcomes.append(events.receive(connection, event, grant_handler(calls, pause=0.2)))

    threads = [threading.Thread(target=deliver) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(outcomes) == ["duplicate", "duplicate", "duplicate", "processed"]
    assert len(calls) == 1
    assert balance(db, user) == 10


def test_a_failed_event_changes_nothing_and_is_applied_on_the_retry(
    db: Connection, user: UUID
) -> None:
    event = incoming(user)
    calls: list[str] = []
    with pytest.raises(events.HandlerFailedError):
        events.receive(db, event, grant_handler(calls, fail=True))
    assert balance(db, user) == 0  # The grant was rolled back with the handler.
    row = db.execute(
        "select status, attempts, error from webhook_events where event_id = %s",
        (event.event_id,),
    ).fetchone()
    assert row == ("failed", 1, "RuntimeError")
    assert events.receive(db, event, grant_handler(calls)) == "processed"
    assert events.receive(db, event, grant_handler(calls)) == "duplicate"
    assert balance(db, user) == 10


def test_an_event_that_does_not_concern_kyro_is_ignored_once(db: Connection, user: UUID) -> None:
    calls: list[str] = []
    event = incoming(user, kind="customer.created")
    assert events.receive(db, event, grant_handler(calls)) == "ignored"
    assert events.receive(db, event, grant_handler(calls)) == "duplicate"
    assert len(calls) == 1


def test_the_same_id_with_other_content_is_never_applied(db: Connection, user: UUID) -> None:
    calls: list[str] = []
    first = incoming(user, kind="customer.created")
    with db.transaction():
        db.execute(
            "insert into webhook_events (provider, event_id, type) values ('stripe', %s, %s)",
            (first.event_id, first.type),
        )
    other = incoming(user, first.event_id)
    with pytest.raises(events.HandlerFailedError):
        events.receive(db, other, grant_handler(calls))
    assert calls == []
    assert balance(db, user) == 0


# Through the API ---------------------------------------------------------------------------


def body(user: UUID, event_id: str, kind: str = "credits.bought", live: bool = False) -> bytes:
    event = {"id": event_id, "object": "event", "type": kind, "livemode": live,
             "created": int(time.time()), "data": {"object": {"user": str(user)}}}  # fmt: skip
    return json.dumps(event).encode()


def signature(raw: bytes, secret: str = SECRET) -> str:
    at = int(time.time())
    digest = hmac.new(secret.encode(), f"{at}.".encode() + raw, hashlib.sha256).hexdigest()
    return f"t={at},v1={digest}"


@pytest.fixture
def stripe_api(api: TestClient, settings: Settings, monkeypatch: pytest.MonkeyPatch,
               calls: list[str]) -> Iterator[TestClient]:  # fmt: skip
    settings.stripe_webhook_secret = SecretStr(SECRET)

    def handle(connection: Connection, event: events.Incoming, _: Settings) -> bool:
        return grant_handler(calls)(connection, event)

    monkeypatch.setitem(handlers.STRIPE, "credits.bought", handle)
    yield api


@pytest.fixture
def calls() -> list[str]:
    return []


def post(client: TestClient, raw: bytes, header: str | None) -> Any:
    headers = {"content-type": "application/json"}
    if header is not None:
        headers["stripe-signature"] = header
    return client.post("/api/webhooks/stripe", content=raw, headers=headers)


def test_a_signed_event_is_applied_once_through_the_api(
    stripe_api: TestClient, db: Connection, user: UUID, calls: list[str]
) -> None:
    raw = body(user, f"evt_{uuid4().hex}")
    first = post(stripe_api, raw, signature(raw))
    assert first.status_code == 200
    assert first.json()["outcome"] == "processed"
    again = post(stripe_api, raw, signature(raw))  # Stripe's redelivery signs again.
    assert (again.status_code, again.json()["outcome"]) == (200, "duplicate")
    assert balance(db, user) == 10
    assert len(calls) == 1


@pytest.mark.parametrize("header", [None, "t=1,v1=00", "bad"])
def test_an_unsigned_or_badly_signed_event_changes_nothing(
    stripe_api: TestClient, db: Connection, user: UUID, calls: list[str], header: str | None
) -> None:
    event_id = f"evt_{uuid4().hex}"
    raw = body(user, event_id)
    assert post(stripe_api, raw, header).status_code == 400
    assert post(stripe_api, raw, signature(raw, "whsec_attacker")).status_code == 400
    assert calls == []
    assert balance(db, user) == 0
    stored = db.execute("select from webhook_events where event_id = %s", (event_id,)).fetchone()
    assert stored is None


def test_a_live_event_never_reaches_test_billing(
    stripe_api: TestClient, db: Connection, user: UUID, calls: list[str]
) -> None:
    raw = body(user, f"evt_{uuid4().hex}", live=True)
    response = post(stripe_api, raw, signature(raw))
    assert (response.status_code, response.json()["code"]) == (400, "mode_mismatch")
    assert calls == []


def test_a_handler_failure_asks_stripe_to_retry(
    stripe_api: TestClient, db: Connection, user: UUID, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(connection: Connection, event: events.Incoming, _: Settings) -> bool:
        raise RuntimeError("down")

    monkeypatch.setitem(handlers.STRIPE, "credits.bought", broken)
    raw = body(user, f"evt_{uuid4().hex}")
    assert post(stripe_api, raw, signature(raw)).status_code == 500


def test_without_a_signing_secret_nothing_is_accepted(api: TestClient, user: UUID) -> None:
    raw = body(user, f"evt_{uuid4().hex}")
    assert post(api, raw, signature(raw)).status_code == 503


def test_an_oversized_body_is_refused(stripe_api: TestClient) -> None:
    raw = b"{" + b" " * (600 * 1024) + b"}"
    assert post(stripe_api, raw, signature(raw)).status_code == 400
