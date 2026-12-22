"""PKR plans as prepaid periods through Safepay (FR-10.5, FR-10.6, BR-52, D-075). UNVERIFIED.

Each payment is an order that Kyro creates with its amount from the `prices` table. The order is
applied once, when Safepay's own report says it is paid: a first period, the next period of the same
plan, or an upgrade for the rest of the current period at the prorated difference. Downgrades and
cancellations need no payment: the next order is at the lower price, or there is none, and an
unpaid period gets the 7-day grace period and then Free (the entitlement service and the sweep).
"""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import psycopg
import structlog

from kyro_api.billing import plans
from kyro_api.billing.events import Handler, Incoming
from kyro_api.billing.safepay import SafepayClient

log = structlog.stdlib.get_logger(__name__)
Connection = psycopg.Connection[Any]
TOP_UP_MONTHS = 12
_MONTHS = {"month": 1, "year": 12}


def upgrade_charge(old_minor: int, new_minor: int, start: datetime, end: datetime,
                   now: datetime) -> int:  # fmt: skip
    """D-075: (new price - old price) x time left / length of the period, rounded up to the next
    whole rupee (100 paisa), never below zero. Exact integer arithmetic on microseconds."""
    if new_minor <= old_minor or now >= end:
        return 0
    period = _micros(end - start)
    left = _micros(end - max(now, start))
    owed = -(-(new_minor - old_minor) * left // period)  # Ceiling division.
    return -(-owed // 100) * 100


def _micros(delta: Any) -> int:
    return int((delta.days * 86_400 + delta.seconds) * 1_000_000 + delta.microseconds)


def _price(connection: Connection, plan: str | None, add_on: str | None, period: str) -> int:
    row = connection.execute(
        "select amount_minor from prices where plan_id is not distinct from %s "
        "and add_on_id is not distinct from %s and currency = 'PKR' and period = %s",
        (plan, add_on, period),
    ).fetchone()
    if row is None:
        raise LookupError("no PKR price")
    return int(row[0])


def create_order(connection: Connection, client: SafepayClient, user: UUID, *,
                 plan: str | None, period: str, now: datetime | None = None) -> str:  # fmt: skip
    """Prices the order from `prices` (never from the request) and opens a Safepay payment for it.
    `plan` None means a top-up. Returns the tracker."""
    now = now or datetime.now(UTC)
    if plan is None:
        kind, change, amount = "top_up", None, _price(connection, None, "credits_10", "once")
    else:
        kind = "plan"
        current = connection.execute(
            "select plan_id, period, provider, current_period_start, current_period_end, "
            "(select rank from plans where id = s.plan_id) from subscriptions s "
            "where user_id = %s and status <> 'ended' and trial_end is null",
            (user,),
        ).fetchone()
        target_rank = connection.execute("select rank from plans where id = %s", (plan,)).fetchone()
        if target_rank is None:
            raise LookupError("unknown plan")
        if current is None or current[2] != "safepay" or current[4] <= now:
            if current is not None and current[2] != "safepay":
                raise ValueError("already_subscribed")
            change, amount = "new", _price(connection, plan, None, period)
        elif (plan, period) == (current[0], current[1]):
            change, amount = "renew", _price(connection, plan, None, period)
        elif target_rank[0] > current[5] and period == current[1]:
            change = "upgrade"
            amount = upgrade_charge(_price(connection, current[0], None, period),
                                    _price(connection, plan, None, period),
                                    current[3], current[4], now)  # fmt: skip
        else:
            raise ValueError("change_at_renewal")  # Downgrades: pay the lower plan when it ends.
        if amount == 0:
            raise ValueError("no_change")
    order = str(uuid4())
    tracker = client.create_tracker(amount, order)
    connection.execute(
        "insert into payment_orders (id, user_id, provider, tracker, kind, change, plan_id, "
        "period, currency, amount_minor) values (%s, %s, 'safepay', %s, %s, %s, %s, %s, 'PKR', %s)",
        (order, user, tracker, kind, change, plan, "once" if plan is None else period, amount),
    )
    return tracker


def handler(client: SafepayClient) -> Handler:
    def handle(connection: Connection, event: Incoming) -> bool:
        return apply(connection, client, str(event.payload["tracker"]))

    return handle


def apply(connection: Connection, client: SafepayClient, tracker: str,
          now: datetime | None = None) -> bool:  # fmt: skip
    """Brings the order in line with Safepay's report. Runs in billing.events.receive's transaction,
    so a replay finds the order already applied and changes nothing."""
    now = now or datetime.now(UTC)
    order = connection.execute(
        "select id, user_id, kind, change, plan_id, period, amount_minor, status "
        "from payment_orders where tracker = %s for update",
        (tracker,),
    ).fetchone()
    if order is None:
        return False  # Not a Kyro order.
    order_id, user, kind, change, plan, period, amount, status = order
    state, paid_minor, currency = client.state(tracker)
    if state == "paid" and status == "open":
        if (paid_minor, currency) != (amount, "PKR"):
            raise ValueError("paid amount differs from the order")  # Retried, then seen failed.
        connection.execute("select private.lock_account(%s)", (user,))
        if kind == "top_up":
            _grant_top_up(connection, user, tracker, now)
        else:
            _extend(connection, user, tracker, change, plan, period, now)
        connection.execute(
            "update payment_orders set status = 'paid', paid_at = %s where id = %s", (now, order_id)
        )
        _invoice(connection, user, tracker, amount, "paid", now, kind)
    elif state == "reversed" and status == "paid":
        _reverse(connection, user, tracker, kind, now)
        connection.execute("update payment_orders set status = 'reversed' where id = %s",
                           (order_id,))  # fmt: skip
        connection.execute("update invoices set status = 'refunded' where provider = 'safepay' "
                           "and provider_invoice_id = %s", (tracker,))  # fmt: skip
    elif state == "failed" and status == "open":
        connection.execute("update payment_orders set status = 'failed' where id = %s",
                           (order_id,))  # fmt: skip
    else:
        return False  # Nothing new: still open, or already applied.
    log.info("safepay_order_applied", kind=kind, change=change, state=state)
    if kind == "plan":
        plans.reconcile(connection, user, now=now)
    return True


def _extend(connection: Connection, user: UUID, tracker: str, change: str, plan: str,
            period: str, now: datetime) -> None:  # fmt: skip
    months = _MONTHS[period]
    current = connection.execute(
        "select id, plan_id, provider, current_period_end from subscriptions "
        "where user_id = %s and status <> 'ended' for update",
        (user,),
    ).fetchone()
    same = current is not None and current[2] == "safepay"
    if same and current is not None and change == "upgrade" and current[3] > now:
        connection.execute("update subscriptions set plan_id = %s, scheduled_plan_id = null "
                           "where id = %s", (plan, current[0]))  # fmt: skip
        return
    if same and current is not None and change == "renew" and current[1] == plan:
        # The next period starts when the paid one ends, or now if it has run out.
        connection.execute(
            "update subscriptions set status = 'active', past_due_since = null, "
            "current_period_start = greatest(current_period_end, %s), "
            "current_period_end = greatest(current_period_end, %s) + make_interval(months => %s) "
            "where id = %s",
            (now, now, months, current[0]),
        )
        return
    # A first period, or an order that no longer fits the account (it changed while the customer
    # paid): the payment buys one full period of the plan from now.
    if current is not None:
        if current[2] not in (None, "safepay"):
            raise ValueError("paid in PKR while subscribed in USD")  # Seen failed; team refunds.
        connection.execute("update subscriptions set status = 'ended' where id = %s", (current[0],))
    connection.execute(
        "insert into subscriptions (user_id, plan_id, provider, provider_subscription_id, "
        "currency, period, status, current_period_start, current_period_end) "
        "values (%s, %s, 'safepay', %s, 'PKR', %s, 'active', %s, %s + make_interval(months => %s))",
        (user, plan, tracker, period, now, now, months),
    )


def _grant_top_up(connection: Connection, user: UUID, tracker: str, now: datetime) -> None:
    quantity = connection.execute("select quantity from add_ons where id = 'credits_10'").fetchone()
    assert quantity is not None  # noqa: S101 - in the plans migration
    connection.execute(
        "select from private.grant_credits(%s, 'top_up', %s, %s, %s + make_interval(months => %s),"
        " %s)",
        (user, quantity[0], now, now, TOP_UP_MONTHS, f"top_up:safepay:{tracker}"),
    )


def _reverse(connection: Connection, user: UUID, tracker: str, kind: str, now: datetime) -> None:
    """A refunded or disputed payment: a top-up's unspent credits go (D-026); a plan period's paid
    time ends now, and the account falls back to Free after the grace rules."""
    if kind == "top_up":
        grant = connection.execute(
            "select id from credit_grants where kind = 'top_up' and idempotency_key = %s",
            (f"top_up:safepay:{tracker}",),
        ).fetchone()
        if grant is not None:
            connection.execute("select from private.revoke_grant(%s)", (grant[0],))
        return
    connection.execute(
        "update subscriptions set status = 'ended' where user_id = %s and provider = 'safepay' "
        "and status <> 'ended'",
        (user,),
    )


def _invoice(connection: Connection, user: UUID, tracker: str, amount: int, status: str,
             now: datetime, kind: str) -> None:  # fmt: skip
    connection.execute(
        "insert into invoices (user_id, provider, provider_invoice_id, livemode, currency, "
        "amount_minor, tax_minor, status, issued_at, description) "
        "values (%s, 'safepay', %s, false, 'PKR', %s, 0, %s, %s, %s) "
        "on conflict (provider, provider_invoice_id) do nothing",
        (user, tracker, amount, status, now, kind),
    )
