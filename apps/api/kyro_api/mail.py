"""Billing emails: receipt, payment failed with 7-day grace, renewal reminder (FR-10.18, D-079).

Billing emails are always sent on paid plans, so they carry no unsubscribe link (FR-10.18). They are
queued in `email_log` by the event that causes them, once per invoice or period (a unique key), and
a worker sends them through Resend. `email_log` holds neither the address nor the text: the sender
reads both from the stored records at send time, so a deleted account gets nothing.

Without RESEND_API_KEY and EMAIL_FROM nothing is sent and the rows wait; a row more than 3 days old
is then dropped as `suppressed`, so a late setup never sends stale news.
"""

import html
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import httpx2
import psycopg
import structlog

from kyro_api.entitlements import GRACE
from kyro_api.settings import Settings

log = structlog.stdlib.get_logger(__name__)
Connection = psycopg.Connection[Any]

API = "https://api.resend.com"
TIMEOUT = httpx2.Timeout(15.0, connect=5.0)
STALE = timedelta(days=3)
MOST_ATTEMPTS = 8
REMINDER_AHEAD = timedelta(days=7)
KINDS = ("receipt", "payment_failed", "renewal_reminder")


def queue(connection: Connection, user: UUID, kind: str, ref: str) -> None:
    """Once per (kind, ref): a replayed event queues nothing new."""
    if kind not in KINDS:
        raise ValueError(kind)
    connection.execute(
        "insert into email_log (user_id, kind, idempotency_key, ref) values (%s, %s, %s, %s) "
        "on conflict (user_id, idempotency_key) do nothing",
        (user, kind, f"{kind}:{ref}", ref),
    )


@dataclass(frozen=True)
class Message:
    to: str
    subject: str
    text: str


def _money(amount_minor: int, currency: str) -> str:
    return f"${amount_minor / 100:,.2f}" if currency == "USD" else f"Rs {amount_minor / 100:,.0f}"


def _day(value: datetime) -> str:
    return value.astimezone(UTC).strftime("%d %B %Y")


def compose(connection: Connection, row: dict[str, Any], settings: Settings) -> Message | None:
    """The email for a queued row, from the stored records; None when there is nothing to say."""
    found = connection.execute(
        "select email from auth.users where id = %s", (row["user_id"],)
    ).fetchone()
    if not found or not found[0]:
        return None
    to, kind, ref = found[0], row["kind"], row["ref"]
    billing = f"{settings.site_url}/settings?tab=billing"
    if kind in ("receipt", "payment_failed"):
        invoice = connection.execute(
            "select amount_minor, currency, number, hosted_url, status from invoices "
            "where user_id = %s and provider_invoice_id = %s",
            (row["user_id"], ref),
        ).fetchone()
        if invoice is None:
            return None
        amount, currency, number, hosted, status = invoice
        named = f"invoice {number}" if number else "your invoice"
        link = hosted or billing
        if kind == "receipt":
            if status not in ("paid", "refunded") or amount <= 0:
                return None
            return Message(to, f"Payment received: {_money(amount, currency)}",
                           f"Thank you. We received {_money(amount, currency)} for {named}.\n\n"
                           f"Invoice: {link}\nPlan & billing: {billing}\n")  # fmt: skip
        if status != "failed":
            return None  # Paid since: no bad news to send.
        grace = connection.execute(
            "select past_due_since from subscriptions where user_id = %s and status = 'past_due' "
            "order by past_due_since limit 1",
            (row["user_id"],),
        ).fetchone()
        if not grace or not grace[0]:
            return None  # No plan in grace (a first checkout that failed is shown on screen).
        until = f" until {_day(grace[0] + GRACE)}"
        return Message(to, "Your Kyro payment did not go through",
                       f"We could not take {_money(amount, currency)} for {named}. Your plan "
                       f"keeps working{until}. Update your card or pay the invoice to keep it.\n\n"
                       f"Pay or update the card: {link}\nPlan & billing: {billing}\n\n"
                       "If nothing is paid by then, the account moves to Free. Your data and "
                       "history are kept.\n")  # fmt: skip
    if kind == "renewal_reminder":
        subscription, _, end = ref.rpartition(":")
        current = connection.execute(
            "select s.provider, s.status, s.cancel_at_period_end, s.current_period_end, p.name "
            "from subscriptions s join plans p on p.id = s.plan_id "
            "where s.user_id = %s and s.id::text = %s",
            (row["user_id"], subscription),
        ).fetchone()
        if current is None:
            return None
        provider, status, cancelling, period_end, plan = current
        if status != "active" or cancelling or period_end.date().isoformat() != end:
            return None  # Cancelled, changed or already renewed since it was queued.
        price = connection.execute(
            "select pr.amount_minor, pr.currency from prices pr join subscriptions s "
            "on pr.plan_id = s.plan_id and pr.currency = s.currency and pr.period = s.period "
            "where s.id::text = %s",
            (subscription,),
        ).fetchone()
        cost = f" for {_money(price[0], price[1])}" if price else ""
        if provider == "stripe":
            return Message(to, f"Your Kyro {plan} plan renews on {_day(period_end)}",
                           f"Your {plan} plan renews on {_day(period_end)}{cost}. Nothing to do "
                           "if you want to keep it. To change or cancel it: "
                           f"{billing}\n")  # fmt: skip
        return Message(to, f"Your Kyro {plan} plan ends on {_day(period_end)}",
                       f"Your prepaid {plan} plan ends on {_day(period_end)}. Pay for the next "
                       f"period{cost} to keep it: {billing}\nIf you do nothing, the account "
                       "moves to Free and keeps its data.\n")  # fmt: skip
    return None


def queue_renewal_reminders(connection: Connection, *, now: datetime | None = None) -> int:
    """Daily. Yearly Stripe plans and every prepaid PKR period, 7 days before the period ends."""
    now = now or datetime.now(UTC)
    rows = connection.execute(
        "select id, user_id, current_period_end from subscriptions "
        "where status = 'active' and not cancel_at_period_end and plan_id <> 'free' "
        "and (provider = 'safepay' or (provider = 'stripe' and period = 'year')) "
        "and current_period_end > %s and current_period_end <= %s",
        (now, now + REMINDER_AHEAD),
    ).fetchall()
    for subscription, user, end in rows:
        queue(connection, user, "renewal_reminder", f"{subscription}:{end.date().isoformat()}")
    return len(rows)


class SendError(Exception):
    def __init__(self, code: str, *, retry: bool):
        super().__init__(code)
        self.code, self.retry = code, retry


class Resend:
    def __init__(self, settings: Settings, *, transport: httpx2.BaseTransport | None = None):
        self.sender = settings.email_from
        self._http = httpx2.Client(
            base_url=API,
            timeout=TIMEOUT,
            transport=transport,
            headers={
                "Authorization": f"Bearer {settings.resend_api_key.get_secret_value()}",
                "User-Agent": "kyro-billing/1",  # Resend refuses a request without one.
            },
        )

    def __repr__(self) -> str:  # Never print the key.
        return "Resend()"

    def send(self, message: Message, *, key: str) -> str:
        body = {
            "from": self.sender,
            "to": [message.to],
            "subject": message.subject,
            "text": message.text,
            "html": '<pre style="font-family:inherit;white-space:pre-wrap">'
            f"{html.escape(message.text)}</pre>",
            "tags": [{"name": "category", "value": "billing"}],
        }
        try:
            response = self._http.post("/emails", json=body, headers={"Idempotency-Key": key})
        except httpx2.HTTPError:
            raise SendError("resend_unreachable", retry=True) from None
        if response.status_code == 200:
            sent = response.json().get("id") if response.content else None
            if isinstance(sent, str) and sent:
                return sent
            raise SendError("resend_bad_answer", retry=True)
        retry = response.status_code in (409, 429) or response.status_code >= 500
        raise SendError(f"resend_{response.status_code}", retry=retry)


def configured(settings: Settings) -> bool:
    return bool(settings.resend_api_key.get_secret_value() and settings.email_from)


def deliver(connection: Connection, sender: Resend | None, settings: Settings, *,
            now: datetime | None = None, most: int = 50) -> int:  # fmt: skip
    """Sends the due rows, one transaction each. Returns how many were sent."""
    now = now or datetime.now(UTC)
    sent = 0
    for _ in range(most):
        with connection.transaction():
            found = connection.execute(
                "select id, user_id, kind, ref, attempts, created_at from email_log "
                "where status = 'queued' and kind = any(%s) and next_attempt_at <= %s "
                "order by next_attempt_at for update skip locked limit 1",
                (list(KINDS), now),
            ).fetchone()
            if found is None:
                break
            row = dict(zip(("id", "user_id", "kind", "ref", "attempts", "created_at"), found,
                           strict=True))  # fmt: skip
            try:
                with connection.transaction():
                    message = compose(connection, row, settings)
            except psycopg.Error:  # One bad row never stops the others.
                log.exception("email_compose_failed", kind=row["kind"])
                connection.execute(
                    "update email_log set status = 'failed', error_code = 'compose_failed' "
                    "where id = %s",
                    (row["id"],),
                )
                continue
            if message is None or now - row["created_at"] > STALE or sender is None:
                if sender is None and message is not None and now - row["created_at"] <= STALE:
                    break  # Not set up yet: leave it queued.
                connection.execute(
                    "update email_log set status = 'suppressed', error_code = %s where id = %s",
                    ("too_old" if message else "nothing_to_send", row["id"]),
                )
                continue
            try:
                provider_id = sender.send(message, key=f"kyro-email-{row['id']}")
            except SendError as error:
                attempts = row["attempts"] + 1
                final = not error.retry or attempts >= MOST_ATTEMPTS
                connection.execute(
                    "update email_log set attempts = %s, error_code = %s, status = %s, "
                    "next_attempt_at = %s where id = %s",
                    (attempts, error.code, "failed" if final else "queued",
                     now + timedelta(minutes=2 ** attempts), row["id"]),
                )  # fmt: skip
                log.warning("email_failed", kind=row["kind"], code=error.code, final=final)
                continue
            connection.execute(
                "update email_log set status = 'sent', sent_at = %s, provider_message_id = %s, "
                "error_code = null where id = %s",
                (now, provider_id, row["id"]),
            )
            sent += 1
    return sent
