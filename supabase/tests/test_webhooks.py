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
from kyro_api.billing import events, handlers, webhooks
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


def deliver_together(
    database_url: str, event: events.Incoming, deliveries: list[events.Handler]
) -> list[str]:
    """Each handler in its own thread and connection, all released at once. A thread's error is
    returned as its outcome, so a failure names its cause."""
    outcomes: list[str] = []
    start = threading.Barrier(len(deliveries))

    def deliver(handler: events.Handler) -> None:
        try:
            with psycopg.connect(database_url, autocommit=True) as connection:
                start.wait()
                outcomes.append(events.receive(connection, event, handler))
        except Exception as error:
            outcomes.append(type(error).__name__)

    threads = [threading.Thread(target=deliver, args=(h,)) for h in deliveries]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return outcomes


def test_two_deliveries_at_the_same_moment_apply_once(database_url: str, db: Connection,
                                                      user: UUID) -> None:  # fmt: skip
    event = incoming(user)
    calls: list[str] = []
    outcomes = deliver_together(database_url, event, [grant_handler(calls, pause=0.2)] * 4)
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


def test_when_one_of_two_simultaneous_deliveries_fails_the_other_applies_it(
    database_url: str, db: Connection, user: UUID
) -> None:
    event = incoming(user)
    calls: list[str] = []
    outcomes = deliver_together(
        database_url,
        event,
        [grant_handler(calls, pause=0.2, fail=True), grant_handler(calls, pause=0.2)],
    )
    # Whichever ran first: the failing one is rolled back and the other applies the event once.
    assert sorted(outcomes) in (["HandlerFailedError", "processed"], ["duplicate", "processed"])
    assert balance(db, user) == 10


def test_receive_needs_an_autocommit_connection(connection: Connection, user: UUID) -> None:
    with pytest.raises(RuntimeError, match="autocommit"):
        events.receive(connection, incoming(user), grant_handler([]))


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
    with pytest.raises(events.EventIdReusedError):
        events.receive(db, other, grant_handler(calls))
    assert calls == []
    assert balance(db, user) == 0
    row = db.execute(
        "select status, error from webhook_events where event_id = %s", (first.event_id,)
    ).fetchone()
    assert row == ("failed", "id_reused")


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
               calls: list[str], database_url: str) -> Iterator[TestClient]:  # fmt: skip
    settings.stripe_webhook_secret = SecretStr(SECRET)

    def connect() -> Iterator[Connection]:
        with psycopg.connect(database_url, autocommit=True) as connection:
            yield connection

    api.app.dependency_overrides[webhooks.connector] = lambda: connect  # type: ignore[attr-defined]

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


def test_a_test_event_never_reaches_live_billing(
    stripe_api: TestClient, settings: Settings, user: UUID, calls: list[str]
) -> None:
    settings.billing_live_mode = True
    raw = body(user, f"evt_{uuid4().hex}")
    assert post(stripe_api, raw, signature(raw)).json()["code"] == "mode_mismatch"
    assert calls == []


@pytest.mark.parametrize("value", ["é" * 64, "²", "0" * 63])
def test_strange_signature_values_are_refused_not_errors(
    stripe_api: TestClient, user: UUID, value: str
) -> None:
    raw = body(user, f"evt_{uuid4().hex}")
    at = int(time.time())
    for header in (f"t={at},v1={value}", f"t={value},v1={'0' * 64}"):
        response = stripe_api.post(
            "/api/webhooks/stripe",
            content=raw,
            headers={"stripe-signature": header.encode("latin-1")},  # type: ignore[dict-item]
        )
        assert response.status_code == 400


def test_a_timestamp_changed_after_signing_is_refused(stripe_api: TestClient, user: UUID) -> None:
    raw = body(user, f"evt_{uuid4().hex}")
    signed = signature(raw)
    at = int(signed.split(",")[0][2:])
    assert post(stripe_api, raw, signed.replace(f"t={at}", f"t={at + 1}")).status_code == 400


def test_a_failed_delivery_is_applied_on_stripes_redelivery(
    stripe_api: TestClient, db: Connection, user: UUID, monkeypatch: pytest.MonkeyPatch,
    calls: list[str],
) -> None:  # fmt: skip
    def broken(connection: Connection, event: events.Incoming, _: Settings) -> bool:
        raise RuntimeError("down")

    event_id = f"evt_{uuid4().hex}"
    raw = body(user, event_id)
    with monkeypatch.context() as patch:
        patch.setitem(handlers.STRIPE, "credits.bought", broken)
        assert post(stripe_api, raw, signature(raw)).status_code == 500
    status = "select status from webhook_events where event_id = %s"
    assert db.execute(status, (event_id,)).fetchone() == ("failed",)
    again = post(stripe_api, raw, signature(raw))
    assert (again.status_code, again.json()["outcome"]) == (200, "processed")
    assert db.execute(status, (event_id,)).fetchone() == ("processed",)
    assert balance(db, user) == 10


def test_a_reused_id_is_refused_without_a_retry(stripe_api: TestClient, user: UUID) -> None:
    event_id = f"evt_{uuid4().hex}"
    raw = body(user, event_id, kind="customer.created")
    assert post(stripe_api, raw, signature(raw)).json()["outcome"] == "ignored"
    other = body(user, event_id, live=False).replace(b"credits.bought", b"customer.updated")
    assert post(stripe_api, other, signature(other)).status_code == 200  # Already ignored.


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
