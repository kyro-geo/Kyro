"""Billing emails: receipt, payment failed with grace, renewal reminder (FR-10.18, BR-52, D-079)."""

import json
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import httpx2
import psycopg
import pytest
from kyro_api import mail
from kyro_api.settings import Settings
from pydantic import SecretStr
from seed import insert

Connection = psycopg.Connection[Any]
NOW = datetime.now(UTC)


def account(db: Connection) -> tuple[UUID, str]:
    user, email = uuid4(), f"{uuid4().hex[:8]}@example.test"
    db.execute("insert into auth.users (id, email) values (%s, %s)", (user, email))
    return user, email


def subscription(db: Connection, user: UUID, **values: Any) -> UUID:
    row = {"plan_id": "starter", "provider": "stripe", "currency": "USD", "period": "month",
           "status": "active", "provider_subscription_id": f"sub_{uuid4().hex[:10]}",
           "current_period_start": NOW - timedelta(days=20),
           "current_period_end": NOW + timedelta(days=10)} | values  # fmt: skip
    return insert(db, "subscriptions", user_id=user, **row)


def invoice(db: Connection, user: UUID, status: str, amount: int = 1900) -> str:
    ref = f"in_{uuid4().hex[:10]}"
    insert(db, "invoices", user_id=user, provider="stripe", provider_invoice_id=ref,
           livemode=False, currency="USD", amount_minor=amount, status=status, issued_at=NOW,
           number="KY-0001", hosted_url="https://invoice.stripe.com/i/x")  # fmt: skip
    return ref


class FakeResend:
    def __init__(self) -> None:
        self.sent: list[dict[str, Any]] = []
        self.keys: list[str] = []
        self.answer = 200
        self.name = "error"

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        assert request.headers["Authorization"] == "Bearer re_test"
        assert request.headers["User-Agent"]
        if self.answer != 200:
            return httpx2.Response(self.answer, json={"name": self.name})
        key = request.headers["Idempotency-Key"]
        if key not in self.keys:  # Resend sends once per key.
            self.keys.append(key)
            self.sent.append(json.loads(request.content))
        return httpx2.Response(200, json={"id": f"re_{key[-12:]}"})


@pytest.fixture
def resend(settings: Settings) -> tuple[FakeResend, mail.Resend]:
    settings.resend_api_key = SecretStr("re_test")
    settings.email_from = "Kyro <billing@kyro.test>"
    fake = FakeResend()
    return fake, mail.Resend(settings, transport=httpx2.MockTransport(fake))


def statuses(db: Connection, user: UUID) -> list[tuple[str, str]]:
    return db.execute(
        "select kind, status from email_log where user_id = %s order by created_at, kind", (user,)
    ).fetchall()


def deliver(database_url: str, sender: mail.Resend | None, settings: Settings,
            now: datetime | None = None) -> int:  # fmt: skip
    with psycopg.connect(database_url, autocommit=True) as connection:
        return mail.deliver(
            connection,
            sender,
            settings,
            now=now or datetime.now(UTC) + timedelta(seconds=1),
            most=10_000,
        )  # The test database is shared.


def test_a_receipt_is_queued_once_and_sent_once(
    db: Connection, database_url: str, settings: Settings, resend: tuple[FakeResend, mail.Resend]
) -> None:
    fake, sender = resend
    user, email = account(db)
    ref = invoice(db, user, "paid")
    mail.queue(db, user, "receipt", ref)
    mail.queue(db, user, "receipt", ref)  # A replayed invoice.paid.
    assert deliver(database_url, sender, settings) >= 1
    assert deliver(database_url, sender, settings) == 0
    mine = [m for m in fake.sent if m["to"] == [email]]
    assert len(mine) == 1
    assert mine[0]["subject"] == "Payment received: $19.00"
    assert "invoice KY-0001" in mine[0]["text"] and "unsubscribe" not in mine[0]["text"].lower()
    assert mine[0]["from"] == "Kyro <billing@kyro.test>"
    assert statuses(db, user) == [("receipt", "sent")]


def test_payment_failed_names_the_grace_end_and_is_dropped_once_paid(
    db: Connection, database_url: str, settings: Settings, resend: tuple[FakeResend, mail.Resend]
) -> None:
    fake, sender = resend
    user, email = account(db)
    subscription(db, user, status="past_due", past_due_since=NOW)
    ref = invoice(db, user, "failed")
    mail.queue(db, user, "payment_failed", ref)
    deliver(database_url, sender, settings)
    [message] = [m for m in fake.sent if m["to"] == [email]]
    assert message["subject"] == "Your Kyro payment did not go through"
    assert f"until {(NOW + timedelta(days=7)).strftime('%d %B %Y')}" in message["text"]
    assert "<script" not in message["html"]

    later, later_email = account(db)
    subscription(db, later, status="past_due", past_due_since=NOW)
    paid = invoice(db, later, "failed")
    mail.queue(db, later, "payment_failed", paid)
    db.execute("update invoices set status = 'paid' where provider_invoice_id = %s", (paid,))
    deliver(database_url, sender, settings)
    assert not [m for m in fake.sent if m["to"] == [later_email]]
    assert statuses(db, later) == [("payment_failed", "suppressed")]


def test_stripe_events_queue_the_emails(db: Connection) -> None:
    from kyro_api.billing.events import Incoming
    from kyro_api.billing.stripe_handlers import invoice_changed

    user, _ = account(db)
    db.execute("insert into billing_customers (user_id, provider, customer_id, livemode) "
               "values (%s, 'stripe', %s, false)", (user, f"cus_{uuid4().hex[:8]}"))  # fmt: skip
    customer = db.execute("select customer_id from billing_customers where user_id = %s",
                          (user,)).fetchone()[0]  # type: ignore[index]  # fmt: skip
    for kind, obj in (("invoice.payment_failed", {"amount_due": 1900}),
                      ("invoice.paid", {"amount_paid": 1900}),
                      ("invoice.paid", {"amount_paid": 0})):  # fmt: skip
        payload = {"id": f"in_{uuid4().hex[:10]}", "customer": customer, "currency": "usd",
                   "created": int(NOW.timestamp())} | obj  # fmt: skip
        event = Incoming(provider="stripe", event_id=f"evt_{uuid4().hex}", type=kind,
                         livemode=False, payload=payload)  # fmt: skip
        assert invoice_changed(db, event, Settings(_env_file=None))
    # A $0 invoice (a trial or a 100% coupon) sends no receipt.
    assert sorted(statuses(db, user)) == [("payment_failed", "queued"), ("receipt", "queued")]


def test_nothing_is_sent_without_a_key_and_old_rows_are_dropped(
    db: Connection, database_url: str, settings: Settings
) -> None:
    user, _ = account(db)
    mail.queue(db, user, "receipt", invoice(db, user, "paid"))
    deliver(database_url, None, settings)
    assert statuses(db, user) == [("receipt", "queued")]
    deliver(database_url, None, settings, now=datetime.now(UTC) + timedelta(days=4))
    assert statuses(db, user) == [("receipt", "suppressed")]


@pytest.mark.parametrize(("answer", "status"), [(429, "queued"), (500, "queued"),
                                                (422, "failed"), (403, "failed")])  # fmt: skip
def test_resend_errors_retry_or_fail(
    db: Connection, database_url: str, settings: Settings,
    resend: tuple[FakeResend, mail.Resend], answer: int, status: str,
) -> None:  # fmt: skip
    fake, sender = resend
    fake.answer = answer
    user, _ = account(db)
    mail.queue(db, user, "receipt", invoice(db, user, "paid"))
    deliver(database_url, sender, settings)
    row = db.execute("select status, attempts, error_code, next_attempt_at from email_log "
                     "where user_id = %s", (user,)).fetchone()  # fmt: skip
    assert row is not None and row[0] == status and row[1] == 1
    assert row[2] == f"resend_{answer}" and row[3] > NOW


def test_renewal_reminders_for_yearly_and_prepaid_plans_only(
    db: Connection, database_url: str, settings: Settings, resend: tuple[FakeResend, mail.Resend]
) -> None:
    fake, sender = resend
    yearly, yearly_email = account(db)
    subscription(db, yearly, period="year", current_period_end=NOW + timedelta(days=5))
    monthly, _ = account(db)
    subscription(db, monthly, current_period_end=NOW + timedelta(days=5))
    prepaid, prepaid_email = account(db)
    subscription(db, prepaid, provider="safepay", currency="PKR",
                 provider_subscription_id=None,
                 current_period_end=NOW + timedelta(days=3))  # fmt: skip
    leaving, _ = account(db)
    subscription(db, leaving, period="year", cancel_at_period_end=True,
                 current_period_end=NOW + timedelta(days=5))  # fmt: skip
    with psycopg.connect(database_url, autocommit=True) as connection:
        mail.queue_renewal_reminders(connection, now=NOW)
        mail.queue_renewal_reminders(connection, now=NOW)  # Daily: once per period.
    assert statuses(db, yearly) == [("renewal_reminder", "queued")]
    assert statuses(db, monthly) == [] and statuses(db, leaving) == []
    deliver(database_url, sender, settings)
    [renews] = [m for m in fake.sent if m["to"] == [yearly_email]]
    assert renews["subject"].startswith("Your Kyro Starter plan renews on")
    assert "$" not in renews["text"]  # The amount is on the invoice: no guessed price here.
    [ends] = [m for m in fake.sent if m["to"] == [prepaid_email]]
    assert ends["subject"].startswith("Your Kyro Starter plan ends on")
    assert "Pay for the next period" in ends["text"]


def test_email_log_holds_no_address_or_text(db: Connection) -> None:
    user, email = account(db)
    mail.queue(db, user, "receipt", invoice(db, user, "paid"))
    row = db.execute("select to_jsonb(e)::text from email_log e where user_id = %s",
                     (user,)).fetchone()  # fmt: skip
    assert row is not None and email not in row[0] and "Payment" not in row[0]


def test_a_row_that_cannot_be_composed_fails_alone(
    db: Connection, database_url: str, settings: Settings, resend: tuple[FakeResend, mail.Resend]
) -> None:
    _, sender = resend
    broken, _ = account(db)
    mail.queue(db, broken, "renewal_reminder", "not-a-uuid:2026-12-29")
    db.execute("update email_log set next_attempt_at = now() - interval '1 hour' "
               "where user_id = %s", (broken,))  # fmt: skip
    fine, _ = account(db)
    mail.queue(db, fine, "receipt", invoice(db, fine, "paid"))
    deliver(database_url, sender, settings)
    assert statuses(db, fine) == [("receipt", "sent")]


def test_payment_failed_waits_for_the_subscription_event(
    db: Connection, database_url: str, settings: Settings, resend: tuple[FakeResend, mail.Resend]
) -> None:
    fake, sender = resend
    user, email = account(db)
    sub = subscription(db, user)  # Still active: the past_due event has not arrived.
    mail.queue(db, user, "payment_failed", invoice(db, user, "failed"))
    deliver(database_url, sender, settings)
    assert statuses(db, user) == [("payment_failed", "queued")]
    db.execute("update subscriptions set status = 'past_due', past_due_since = now() "
               "where id = %s", (sub,))  # fmt: skip
    deliver(
        database_url, sender, settings, now=datetime.now(UTC) + mail.WAIT + timedelta(minutes=1)
    )
    assert statuses(db, user) == [("payment_failed", "sent")]
    assert [m["subject"] for m in fake.sent if m["to"] == [email]] == [
        "Your Kyro payment did not go through"
    ]


def test_a_payment_failed_that_never_gets_grace_fails_visibly(
    db: Connection, database_url: str, settings: Settings, resend: tuple[FakeResend, mail.Resend]
) -> None:
    _, sender = resend
    user, _ = account(db)
    subscription(db, user)  # Active, but its past_due event never comes.
    mail.queue(db, user, "payment_failed", invoice(db, user, "failed"))
    deliver(database_url, sender, settings, now=datetime.now(UTC) + timedelta(days=4))
    assert statuses(db, user) == [("payment_failed", "failed")]
    assert db.execute("select 1 from ops_alerts where kind = 'billing_email_failed' "
                      "and key = 'payment_failed:facts_never_arrived'").fetchone()  # fmt: skip


def test_no_receipt_for_a_refunded_invoice_and_text_is_escaped(
    db: Connection, database_url: str, settings: Settings, resend: tuple[FakeResend, mail.Resend]
) -> None:
    fake, sender = resend
    user, email = account(db)
    mail.queue(db, user, "receipt", invoice(db, user, "refunded"))
    other, other_email = account(db)
    ref = invoice(db, other, "paid")
    db.execute("update invoices set number = '<b>KY</b>' where provider_invoice_id = %s", (ref,))
    mail.queue(db, other, "receipt", ref)
    deliver(database_url, sender, settings)
    assert statuses(db, user) == [("receipt", "suppressed")]
    [message] = [m for m in fake.sent if m["to"] == [other_email]]
    assert "<b>KY</b>" not in message["html"] and "&lt;b&gt;KY&lt;/b&gt;" in message["html"]
    assert not [m for m in fake.sent if m["to"] == [email]]


def test_a_key_reused_with_another_body_fails_at_once(
    db: Connection, database_url: str, settings: Settings, resend: tuple[FakeResend, mail.Resend]
) -> None:
    fake, sender = resend
    fake.answer, fake.name = 409, "invalid_idempotent_request"
    user, _ = account(db)
    mail.queue(db, user, "receipt", invoice(db, user, "paid"))
    deliver(database_url, sender, settings)
    assert statuses(db, user) == [("receipt", "failed")]


def test_a_reminder_is_dropped_after_the_plan_is_cancelled(
    db: Connection, database_url: str, settings: Settings, resend: tuple[FakeResend, mail.Resend]
) -> None:
    fake, sender = resend
    user, email = account(db)
    sub = subscription(db, user, period="year", current_period_end=NOW + timedelta(days=5))
    with psycopg.connect(database_url, autocommit=True) as connection:
        mail.queue_renewal_reminders(connection, now=NOW)
    db.execute("update subscriptions set cancel_at_period_end = true where id = %s", (sub,))
    deliver(database_url, sender, settings)
    assert statuses(db, user) == [("renewal_reminder", "suppressed")]
    assert not [m for m in fake.sent if m["to"] == [email]]


def test_a_failed_first_checkout_sends_nothing_and_raises_no_alert(
    db: Connection, database_url: str, settings: Settings, resend: tuple[FakeResend, mail.Resend]
) -> None:
    _, sender = resend
    user, _ = account(db)
    mail.queue(db, user, "payment_failed", invoice(db, user, "failed"))
    deliver(database_url, sender, settings)
    assert statuses(db, user) == [("payment_failed", "suppressed")]
