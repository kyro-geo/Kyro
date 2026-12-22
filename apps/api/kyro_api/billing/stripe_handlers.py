"""What each Stripe event does (FR-10.5, FR-10.6, FR-10.16, BR-52, BR-53, Algorithm 15, D-074).

Every handler runs inside billing.events.receive: its changes commit together with the event's
"processed" mark, exactly once. The plan of an account changes only here, on a signed event.

Subscriptions are read from the subscription object in the event. Stripe does not deliver events in
order, so an event older than the last one applied to the row changes nothing.

A downgrade at the next billing date has already been sent to Stripe as the next invoice's price
(D-074). While `scheduled_plan_id` names that lower plan, the current plan stays until the next
period starts. A lower plan that was not scheduled is a "switch now".
"""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import psycopg
import structlog

from kyro_api import mail
from kyro_api.billing import catalog, plans
from kyro_api.billing.catalog import NOT_SCHEDULED, SCHEDULE_KEY
from kyro_api.billing.events import Incoming
from kyro_api.billing.handlers import STRIPE
from kyro_api.settings import Settings

log = structlog.stdlib.get_logger(__name__)
Connection = psycopg.Connection[Any]

TOP_UP_MONTHS = 12  # FR-10.16: valid 12 months.
# Stripe's subscription states, as Kyro's. "incomplete" is not paid yet: nothing changes.
_STATUS = {
    "active": "active",
    "trialing": "active",  # Kyro never asks Stripe for a trial; treat as paid if it happens.
    "past_due": "past_due",
    "unpaid": "ended",
    "canceled": "ended",
    "incomplete_expired": "ended",
    "paused": "ended",
}


def _when(value: Any) -> datetime | None:
    return datetime.fromtimestamp(int(value), UTC) if value else None


def _user_of(connection: Connection, obj: dict[str, Any]) -> UUID | None:
    """The account, from Kyro's own metadata or from the known customer."""
    metadata = obj.get("metadata") or {}
    value = metadata.get("user_id") or obj.get("client_reference_id")
    if value:
        try:
            user = UUID(str(value))
        except ValueError:
            user = None
        if user and connection.execute("select 1 from profiles where id = %s", (user,)).fetchone():
            return user
    customer = obj.get("customer")
    if isinstance(customer, str):
        row = connection.execute(
            "select user_id from billing_customers where provider = 'stripe' and customer_id = %s",
            (customer,),
        ).fetchone()
        if row:
            return UUID(str(row[0]))
    return None


def _remember_customer(connection: Connection, user: UUID, customer: Any, live: bool) -> None:
    if isinstance(customer, str) and customer.startswith("cus_"):
        connection.execute(
            "insert into billing_customers (user_id, provider, customer_id, livemode) "
            "values (%s, 'stripe', %s, %s) on conflict (user_id, provider) "
            "do update set customer_id = excluded.customer_id, livemode = excluded.livemode",
            (user, customer, live),
        )


def _items(obj: dict[str, Any]) -> list[dict[str, Any]]:
    data = (obj.get("items") or {}).get("data")
    return [item for item in data or [] if isinstance(item, dict)]


def _price(item: dict[str, Any]) -> str | None:
    price = item.get("price")
    return price.get("id") if isinstance(price, dict) else price


def _period(obj: dict[str, Any], item: dict[str, Any]) -> tuple[datetime, datetime] | None:
    # API 2026-12-16.endive keeps the dates on each item; older versions on the subscription.
    start = _when(item.get("current_period_start") or obj.get("current_period_start"))
    end = _when(item.get("current_period_end") or obj.get("current_period_end"))
    return (start, end) if start and end and end > start else None


def _rank(connection: Connection, plan: str) -> int:
    row = connection.execute("select rank from plans where id = %s", (plan,)).fetchone()
    return int(row[0]) if row else -1


def _sync_add_ons(connection: Connection, user: UUID, obj: dict[str, Any],
                  settings: Settings, status: str) -> None:  # fmt: skip
    """Extra questions are a second item (FR-10.16). A removed item is not ended here: it was paid
    to the end of its period, and the entitlement service stops counting it then."""
    for item in _items(obj):
        found = catalog.item_of(settings, _price(item))
        period = _period(obj, item)
        if not (found and found.id == catalog.EXTRA_QUESTIONS and period):
            continue
        state = status if status in ("active", "past_due") else "ended"
        if state != "ended":
            # Added again after a removal in the same period: the removed item's row is still
            # current (it was paid to the end of the period), so it moves to the new item instead
            # of breaking the one-current rule.
            connection.execute(
                "update subscription_add_ons set provider_item_id = %s where user_id = %s "
                "and add_on_id = %s and status <> 'ended' and provider_item_id is distinct from %s "
                "and not exists (select 1 from subscription_add_ons where provider_item_id = %s)",
                (item.get("id"), user, found.id, item.get("id"), item.get("id")),
            )
        connection.execute(
            "insert into subscription_add_ons (user_id, add_on_id, quantity, status, "
            "provider_item_id, current_period_end) values (%s, %s, %s, %s, %s, %s) "
            "on conflict (provider_item_id) do update set quantity = excluded.quantity, "
            "status = excluded.status, current_period_end = excluded.current_period_end",
            (user, found.id, max(1, int(item.get("quantity") or 1)), state, item.get("id"),
             period[1]),
        )  # fmt: skip


def subscription_changed(connection: Connection, event: Incoming, settings: Settings) -> bool:
    obj = event.payload
    status = _STATUS.get(str(obj.get("status")))
    user = _user_of(connection, obj)
    if user is None or status is None:
        return False  # Not Kyro's, or not paid yet.
    plan_items = [
        (item, found)
        for item in _items(obj)
        if (found := catalog.item_of(settings, _price(item))) and found.kind == "plan"
    ]
    if len(plan_items) != 1:
        log.error("stripe_subscription_without_one_plan", items=len(plan_items))
        raise ValueError("a subscription must hold exactly one Kyro plan")
    item, found = plan_items[0]
    period = _period(obj, item)
    if period is None:
        raise ValueError("subscription without a period")
    _remember_customer(connection, user, obj.get("customer"), event.livemode)
    row = connection.execute(
        "select id, plan_id, period, scheduled_plan_id, current_period_start, provider_event_at, "
        "past_due_since, keep_brand_id, status from subscriptions "
        "where provider = 'stripe' and provider_subscription_id = %s for update",
        (obj.get("id"),),
    ).fetchone()
    if (
        row
        and row[5] is not None
        and event.created
        and (
            event.created < row[5]
            or (event.created == row[5] and row[8] == "ended" and status != "ended")
        )
    ):
        # Older than the stored state; or, in the same second, a non-final status after the end
        # (Stripe's cancellation is final).
        log.info("stripe_event_older_than_state")
        return True  # Applied, as a no-op: a newer event already set the row.
    plan, period_name, scheduled = found.id, found.period, None
    keep = row[7] if row else None
    if row:
        _, current, current_period, scheduled_plan, started, _, _, _, was = row
        if (
            was == "ended"
            and status != "ended"
            and connection.execute(
                "select 1 from subscriptions where user_id = %s and status <> 'ended' and id <> %s",
                (user, row[0]),
            ).fetchone()
        ):
            # Kyro ended it after the grace period and the account has a new plan since: Stripe's
            # late payment must not replace it. The team refunds it (runbook).
            log.error("stripe_payment_on_ended_subscription")
            return True
        marker = (obj.get("metadata") or {}).get(SCHEDULE_KEY)
        if isinstance(marker, str):
            # Sent by Kyro with the change itself, so no other event can lose it (D-074).
            scheduled_plan = None if marker == NOT_SCHEDULED else marker
        renewed = period[0] > started
        lower = _rank(connection, found.id) < _rank(connection, current)
        if found.id == scheduled_plan and lower and not renewed:
            # The scheduled downgrade waits for the next period (D-074).
            plan, period_name, scheduled = current, current_period, scheduled_plan
    past_due_since = (row[6] if row else None) or datetime.now(UTC)
    values = {
        "user": user, "plan": plan, "sub": obj.get("id"), "live": event.livemode,
        "period": period_name, "status": status, "start": period[0], "end": period[1],
        "past_due": past_due_since if status == "past_due" else None,
        "cancel": bool(obj.get("cancel_at_period_end")), "scheduled": scheduled,
        "customer": obj.get("customer"), "at": event.created or None,
    }  # fmt: skip
    if row:
        connection.execute(
            "update subscriptions set plan_id = %(plan)s, period = %(period)s, "
            "status = %(status)s, current_period_start = %(start)s, current_period_end = %(end)s, "
            "past_due_since = %(past_due)s, cancel_at_period_end = %(cancel)s, "
            "scheduled_plan_id = %(scheduled)s, provider_customer_id = %(customer)s, "
            "provider_event_at = %(at)s where id = %(id)s",
            values | {"id": row[0]},
        )
    elif status != "ended":
        # Paid: the trial or an older ended row gives way (one current subscription).
        connection.execute(
            "update subscriptions set status = 'ended' where user_id = %s and status <> 'ended'",
            (user,),
        )
        connection.execute(
            "insert into subscriptions (user_id, plan_id, provider, provider_customer_id, "
            "provider_subscription_id, livemode, currency, period, status, current_period_start, "
            "current_period_end, past_due_since, cancel_at_period_end, provider_event_at) values "
            "(%(user)s, %(plan)s, 'stripe', %(customer)s, %(sub)s, %(live)s, 'USD', %(period)s, "
            "%(status)s, %(start)s, %(end)s, %(past_due)s, %(cancel)s, %(at)s)",
            values,
        )
    else:
        # Ended before Kyro saw it start: recorded as ended, so a late "active" event for it is
        # older and changes nothing.
        connection.execute(
            "insert into subscriptions (user_id, plan_id, provider, provider_customer_id, "
            "provider_subscription_id, livemode, currency, period, status, current_period_start, "
            "current_period_end, cancel_at_period_end, provider_event_at) values "
            "(%(user)s, %(plan)s, 'stripe', %(customer)s, %(sub)s, %(live)s, 'USD', %(period)s, "
            "'ended', %(start)s, %(end)s, %(cancel)s, %(at)s)",
            values,
        )
        return True
    _sync_add_ons(connection, user, obj, settings, status)
    plans.reconcile(connection, user, keep_brand=keep)
    log.info("subscription_applied", plan=plan, status=status, scheduled=scheduled)
    return True


def _invoice_subscription(obj: dict[str, Any]) -> str | None:
    parent = obj.get("parent") or {}
    details = parent.get("subscription_details") if isinstance(parent, dict) else None
    value = (details or {}).get("subscription") or obj.get("subscription")
    return value if isinstance(value, str) else None


def _taxes(obj: dict[str, Any]) -> int:
    taxes = obj.get("total_taxes") or []
    return sum(int(t.get("amount") or 0) for t in taxes if isinstance(t, dict))


def _https(value: Any) -> str | None:
    return value if isinstance(value, str) and value.startswith("https://") else None


def invoice_changed(connection: Connection, event: Incoming, settings: Settings) -> bool:
    """invoice.paid and invoice.payment_failed. The record that Plan & billing lists (FR-10.10)."""
    obj = event.payload
    user = _user_of(connection, obj)
    currency = str(obj.get("currency") or "").upper()
    if user is None or currency not in ("USD", "PKR") or not obj.get("id"):
        return False
    paid = event.type == "invoice.paid"
    amount = int((obj.get("amount_paid") if paid else obj.get("amount_due")) or 0)
    connection.execute(
        "insert into invoices (user_id, provider, provider_invoice_id, livemode, currency, "
        "amount_minor, tax_minor, status, issued_at, number, description, hosted_url, pdf_url) "
        "values (%s, 'stripe', %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) "
        "on conflict (provider, provider_invoice_id) do update set status = case "
        "when invoices.status in ('paid', 'refunded') then invoices.status "
        "else excluded.status end, amount_minor = case "
        "when invoices.status in ('paid', 'refunded') then invoices.amount_minor "
        "else excluded.amount_minor end, tax_minor = case "
        "when invoices.status in ('paid', 'refunded') then invoices.tax_minor "
        "else excluded.tax_minor end, number = excluded.number, "
        "hosted_url = excluded.hosted_url, pdf_url = excluded.pdf_url",
        (user, obj["id"], event.livemode, currency, amount, _taxes(obj),
         "paid" if paid else "failed", _when(obj.get("created")) or datetime.now(UTC),
         obj.get("number"), obj.get("billing_reason"), _https(obj.get("hosted_invoice_url")),
         _https(obj.get("invoice_pdf"))),
    )  # fmt: skip
    if paid and amount > 0:
        mail.queue(connection, user, "receipt", obj["id"])
    elif not paid:
        mail.queue(connection, user, "payment_failed", obj["id"])  # Once per invoice, not per try.
    subscription = _invoice_subscription(obj)
    if paid and subscription:
        # The payment arrived: grace ends (BR-52). The subscription event sets the rest.
        connection.execute(
            "update subscriptions set status = 'active', past_due_since = null "
            "where provider = 'stripe' and provider_subscription_id = %s and status = 'past_due'",
            (subscription,),
        )
    return True


def checkout_completed(connection: Connection, event: Incoming, settings: Settings) -> bool:
    """A subscription checkout records the customer; the subscription events do the rest. A top-up
    checkout grants 10 credits through the ledger, once per payment (FR-10.16, BR-53)."""
    obj = event.payload
    user = _user_of(connection, obj)
    if user is None:
        return False
    _remember_customer(connection, user, obj.get("customer"), event.livemode)
    metadata = obj.get("metadata") or {}
    if obj.get("mode") != "payment" or metadata.get("kind") != "top_up":
        return obj.get("mode") == "subscription"
    if obj.get("payment_status") != "paid":
        return False  # A delayed method: nothing until it is paid.
    intent = obj.get("payment_intent")
    currency = str(obj.get("currency") or "").upper()
    if not isinstance(intent, str) or currency not in ("USD", "PKR"):
        raise ValueError("a paid top-up without a payment")
    add_on = connection.execute(
        "select quantity from add_ons where id = %s", (catalog.TOP_UP,)
    ).fetchone()
    assert add_on is not None  # noqa: S101 - in the plans migration
    now = datetime.now(UTC)
    connection.execute(
        "select from private.grant_credits(%s, 'top_up', %s, %s, %s + make_interval(months => %s),"
        " %s)",
        (user, add_on[0], now, now, TOP_UP_MONTHS, f"top_up:stripe:{intent}"),
    )
    connection.execute(
        "insert into invoices (user_id, provider, provider_invoice_id, livemode, currency, "
        "amount_minor, tax_minor, status, issued_at, description) "
        "values (%s, 'stripe', %s, %s, %s, %s, %s, 'paid', %s, 'top_up') "
        "on conflict (provider, provider_invoice_id) do nothing",
        (user, intent, event.livemode, currency, int(obj.get("amount_total") or 0),
         int((obj.get("total_details") or {}).get("amount_tax") or 0), now),
    )  # fmt: skip
    log.info("top_up_granted", credits=add_on[0])
    return True


def payment_reversed(connection: Connection, event: Incoming, settings: Settings) -> bool:
    """charge.refunded and charge.dispute.created: a refunded or disputed top-up's credits can no
    longer be spent. Credits already spent stay spent (D-026)."""
    intent = event.payload.get("payment_intent")
    if not isinstance(intent, str):
        return False
    if event.type == "charge.refunded" and not event.payload.get("refunded"):
        # A partial refund: the team decided an amount by hand; the credits stay (runbook).
        log.warning("stripe_partial_refund")
        return False
    grant = connection.execute(
        "select id from credit_grants where kind = 'top_up' and idempotency_key = %s",
        (f"top_up:stripe:{intent}",),
    ).fetchone()
    connection.execute(
        "update invoices set status = 'refunded' where provider = 'stripe' "
        "and provider_invoice_id = %s",
        (intent,),
    )
    if grant is None:
        return False  # A subscription payment: the subscription events handle it.
    connection.execute("select from private.revoke_grant(%s)", (grant[0],))
    log.info("top_up_revoked", reason=event.type)
    return True


STRIPE.update(
    {
        "customer.subscription.created": subscription_changed,
        "customer.subscription.updated": subscription_changed,
        "customer.subscription.deleted": subscription_changed,
        "invoice.paid": invoice_changed,
        "invoice.payment_failed": invoice_changed,
        "checkout.session.completed": checkout_completed,
        # A delayed payment method: the same grant key, so it is granted once.
        "checkout.session.async_payment_succeeded": checkout_completed,
        "charge.refunded": payment_reversed,
        "charge.dispute.created": payment_reversed,
    }
)
