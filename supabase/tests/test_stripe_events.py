"""Stripe events change the plan, and only they do (FR-10.5, FR-10.6, FR-10.16, FT-49, FT-109,
FT-110, FT-116, IT-07, BR-52, BR-53, D-074). The events are shaped like Stripe's objects in API
version 2026-12-16.endive; nothing here calls Stripe."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest
from kyro_api import credits, entitlements
from kyro_api.billing import events, stripe_handlers  # noqa: F401 - registers the handlers
from kyro_api.billing.handlers import stripe_handler
from kyro_api.settings import Settings
from seed import create_user, insert

Connection = psycopg.Connection[Any]
PRICES = {
    "starter:month": "price_starter_m", "starter:year": "price_starter_y",
    "pro:month": "price_pro_m", "pro:year": "price_pro_y",
    "agency:month": "price_agency_m", "agency:year": "price_agency_y",
    "credits_10:once": "price_credits", "questions_25:month": "price_questions",
}  # fmt: skip
START = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)
MONTH = timedelta(days=31)


@pytest.fixture
def billing() -> Settings:
    return Settings(_env_file=None, stripe_price_ids=PRICES)


class Stripe:
    """Sends events as Stripe would, each newer than the last."""

    def __init__(self, db: Connection, settings: Settings, user: UUID) -> None:
        self.db, self.settings, self.user = db, settings, user
        self.sub = f"sub_{uuid4().hex[:12]}"
        self.customer = f"cus_{uuid4().hex[:12]}"
        self.clock = int(START.timestamp())

    def send(self, kind: str, obj: dict[str, Any], event_id: str | None = None,
             created: int | None = None) -> str:  # fmt: skip
        self.clock += 1
        event = events.Incoming("stripe", event_id or f"evt_{uuid4().hex}", kind, False, obj,
                                created or self.clock)  # fmt: skip
        return events.receive(self.db, event, stripe_handler(self.settings))

    def subscription(self, price: str = "price_starter_m", *, status: str = "active",
                     start: datetime = START, cancel: bool = False,
                     extra: list[dict[str, Any]] | None = None) -> dict[str, Any]:  # fmt: skip
        period = {"current_period_start": int(start.timestamp()),
                  "current_period_end": int((start + MONTH).timestamp())}  # fmt: skip
        items = [{"id": "si_plan", "price": {"id": price}, "quantity": 1, **period}]
        items += [{**item, **period} for item in extra or []]
        return {"id": self.sub, "object": "subscription", "customer": self.customer,
                "status": status, "cancel_at_period_end": cancel,
                "metadata": {"user_id": str(self.user)}, "items": {"data": items}}  # fmt: skip


@pytest.fixture
def user(db: Connection) -> UUID:
    return create_user(db)


@pytest.fixture
def stripe(db: Connection, billing: Settings, user: UUID) -> Stripe:
    return Stripe(db, billing, user)


def plan(db: Connection, user: UUID, now: datetime = START + timedelta(days=2)) -> tuple[str, str]:
    rights = entitlements.load(db, user, now=now)
    return rights.plan.id, rights.source


def row(db: Connection, user: UUID) -> tuple[Any, ...]:
    found = db.execute(
        "select plan_id, status, scheduled_plan_id, cancel_at_period_end from subscriptions "
        "where user_id = %s and status <> 'ended'",
        (user,),
    ).fetchone()
    assert found is not None
    return tuple(found)


def test_a_paid_checkout_replaces_the_trial_only_on_the_webhook(
    db: Connection, stripe: Stripe, user: UUID
) -> None:
    insert(db, "subscriptions", user_id=user, plan_id="starter", status="trialing",
           current_period_start=START, current_period_end=START + timedelta(days=14),
           trial_end=START + timedelta(days=14))  # fmt: skip
    assert plan(db, user) == ("starter", "trial")
    checkout = {"id": "cs_1", "object": "checkout.session", "mode": "subscription",
                "customer": stripe.customer, "client_reference_id": str(user),
                "metadata": {"user_id": str(user)}}  # fmt: skip
    assert stripe.send("checkout.session.completed", checkout) == "processed"
    assert plan(db, user) == ("starter", "trial")  # Not yet: the subscription event decides.
    assert stripe.send("customer.subscription.created", stripe.subscription("price_pro_m")) == (
        "processed"
    )
    assert plan(db, user) == ("pro", "subscription")
    assert db.execute(
        "select customer_id from billing_customers where user_id = %s", (user,)
    ).fetchone() == (stripe.customer,)


def test_a_replayed_subscription_event_changes_nothing(stripe: Stripe, db: Connection,
                                                       user: UUID) -> None:  # fmt: skip
    obj = stripe.subscription()
    same = f"evt_{uuid4().hex}"
    assert stripe.send("customer.subscription.created", obj, event_id=same) == "processed"
    assert stripe.send("customer.subscription.created", obj, event_id=same) == "duplicate"
    count = db.execute("select count(*) from subscriptions where user_id = %s", (user,)).fetchone()
    assert count == (1,)


def test_an_upgrade_applies_at_once_with_the_new_plans_credits(
    stripe: Stripe, db: Connection, user: UUID
) -> None:
    stripe.send("customer.subscription.created", stripe.subscription("price_starter_m"))
    rights = entitlements.load(db, user)
    credits.ensure_monthly_credits(db, rights)
    stripe.send("customer.subscription.updated", stripe.subscription("price_pro_m"))
    assert row(db, user)[:2] == ("pro", "active")
    credits.ensure_monthly_credits(db, entitlements.load(db, user))
    left = db.execute("select private.available_credits(%s)", (user,)).fetchone()
    assert left == (60,)  # Pro's 60 replace Starter's 20 in the same cycle (FR-10.6).


def test_a_scheduled_downgrade_waits_for_the_next_period(
    stripe: Stripe, db: Connection, user: UUID
) -> None:
    stripe.send("customer.subscription.created", stripe.subscription("price_pro_m"))
    shop = insert(db, "brands", user_id=user, domain=f"s{uuid4().hex[:8]}.example", name="S",
                  status="active")  # fmt: skip
    for index in range(20):
        insert(db, "prompts", brand_id=shop, text=f"q{index}", normalized_text=f"q{index}",
               is_branded=False, source="user", status="active",
               activated_at=START - timedelta(days=30 - index))  # fmt: skip
    db.execute("update subscriptions set scheduled_plan_id = 'starter' where user_id = %s", (user,))
    # Kyro has set the next invoice's price to Starter; this period stays Pro.
    stripe.send("customer.subscription.updated", stripe.subscription("price_starter_m"))
    assert row(db, user)[:3] == ("pro", "active", "starter")
    assert plan(db, user) == ("pro", "subscription")
    renewal = stripe.subscription("price_starter_m", start=START + MONTH)
    stripe.send("customer.subscription.updated", renewal)
    assert row(db, user)[:3] == ("starter", "active", None)
    paused = db.execute(
        "select count(*) from prompts where brand_id = %s and pause_reason = 'plan_limit'", (shop,)
    ).fetchone()
    assert paused == (5,)  # Paused, not deleted (BR-52).


def test_undoing_a_scheduled_downgrade_keeps_the_plan(stripe: Stripe, db: Connection,
                                                     user: UUID) -> None:  # fmt: skip
    stripe.send("customer.subscription.created", stripe.subscription("price_pro_m"))
    db.execute("update subscriptions set scheduled_plan_id = null where user_id = %s", (user,))
    stripe.send("customer.subscription.updated", stripe.subscription("price_pro_m"))
    assert row(db, user)[:3] == ("pro", "active", None)


def test_a_lower_plan_that_was_not_scheduled_is_a_switch_now(stripe: Stripe, db: Connection,
                                                            user: UUID) -> None:  # fmt: skip
    stripe.send("customer.subscription.created", stripe.subscription("price_agency_m"))
    keep = insert(db, "brands", user_id=user, domain="b.example", name="B", status="active",
                  created_at=START)  # fmt: skip
    other = insert(db, "brands", user_id=user, domain="a.example", name="A", status="active",
                   created_at=START - timedelta(days=9))  # fmt: skip
    db.execute("update subscriptions set keep_brand_id = %s where user_id = %s", (keep, user))
    stripe.send("customer.subscription.updated", stripe.subscription("price_pro_m"))
    assert row(db, user)[0] == "pro"
    live = db.execute(
        "select id from brands where user_id = %s and archived_at is null", (user,)
    ).fetchall()
    assert live == [(keep,)]  # The chosen brand, not the oldest (FT-110).
    assert other != keep


def test_an_older_event_never_moves_the_subscription_back(stripe: Stripe, db: Connection,
                                                          user: UUID) -> None:  # fmt: skip
    stripe.send("customer.subscription.created", stripe.subscription("price_starter_m"))
    old = stripe.clock
    stripe.send("customer.subscription.updated", stripe.subscription("price_pro_m"))
    stripe.send("customer.subscription.updated", stripe.subscription("price_starter_m"),
                created=old)  # fmt: skip
    assert row(db, user)[0] == "pro"


def test_a_failed_renewal_keeps_the_plan_for_7_days_and_a_payment_ends_grace(
    stripe: Stripe, db: Connection, user: UUID
) -> None:
    stripe.send("customer.subscription.created", stripe.subscription("price_pro_m"))
    stripe.send("customer.subscription.updated",
                stripe.subscription("price_pro_m", status="past_due"))  # fmt: skip
    assert row(db, user)[:2] == ("pro", "past_due")
    since = db.execute(
        "select past_due_since from subscriptions where user_id = %s", (user,)
    ).fetchone()
    assert since and since[0] is not None
    now = since[0] + timedelta(days=6)
    assert plan(db, user, now=now) == ("pro", "grace")
    assert plan(db, user, now=since[0] + timedelta(days=7)) == ("free", "free")
    invoice = {"id": "in_r1", "object": "invoice", "customer": stripe.customer,
               "currency": "usd", "amount_paid": 4900, "amount_due": 4900, "number": "K-0001",
               "billing_reason": "subscription_cycle", "created": stripe.clock,
               "hosted_invoice_url": "https://invoice.stripe.com/i/x",
               "invoice_pdf": "https://pay.stripe.com/invoice/x/pdf", "total_taxes": [],
               "parent": {"type": "subscription_details",
                          "subscription_details": {"subscription": stripe.sub}}}  # fmt: skip
    assert stripe.send("invoice.payment_failed", invoice | {"amount_paid": 0}) == "processed"
    assert stripe.send("invoice.paid", invoice) == "processed"
    assert row(db, user)[:2] == ("pro", "active")
    stored = db.execute(
        "select status, amount_minor, number, pdf_url from invoices where provider_invoice_id = %s",
        ("in_r1",),
    ).fetchone()
    assert stored == ("paid", 4900, "K-0001", "https://pay.stripe.com/invoice/x/pdf")
    # A late "failed" event never marks a paid invoice as failed.
    stripe.send("invoice.payment_failed", invoice)
    status = db.execute(
        "select status from invoices where provider_invoice_id = 'in_r1'"
    ).fetchone()
    assert status == ("paid",)


def test_cancel_keeps_access_to_the_end_of_the_period_then_free(
    stripe: Stripe, db: Connection, user: UUID
) -> None:
    stripe.send("customer.subscription.created", stripe.subscription("price_pro_m"))
    stripe.send("customer.subscription.updated", stripe.subscription("price_pro_m", cancel=True))
    assert row(db, user)[3] is True
    assert plan(db, user, now=START + MONTH - timedelta(minutes=1))[0] == "pro"
    assert plan(db, user, now=START + MONTH)[0] == "free"
    stripe.send("customer.subscription.deleted",
                stripe.subscription("price_pro_m", status="canceled"))  # fmt: skip
    assert db.execute(
        "select count(*) from subscriptions where user_id = %s and status <> 'ended'", (user,)
    ).fetchone() == (0,)


def test_an_unknown_customer_or_an_unpaid_start_changes_nothing(stripe: Stripe, db: Connection,
                                                                user: UUID) -> None:  # fmt: skip
    stranger = stripe.subscription() | {"metadata": {}, "customer": "cus_unknown"}
    assert stripe.send("customer.subscription.created", stranger) == "ignored"
    assert stripe.send("customer.subscription.created",
                       stripe.subscription(status="incomplete")) == "ignored"  # fmt: skip
    assert plan(db, user)[0] == "free"


def test_a_subscription_without_a_kyro_plan_fails_and_is_retried(stripe: Stripe) -> None:
    with pytest.raises(events.HandlerFailedError):
        stripe.send("customer.subscription.created", stripe.subscription("price_unknown"))


def test_extra_questions_raise_the_limit_while_paid(stripe: Stripe, db: Connection,
                                                   user: UUID) -> None:  # fmt: skip
    extra = [{"id": "si_q", "price": {"id": "price_questions"}, "quantity": 1}]
    stripe.send("customer.subscription.created", stripe.subscription(extra=extra))
    rights = entitlements.load(db, user, now=START + timedelta(days=2))
    assert rights.limit("questions") == 15 + 25
    # Not renewed: the add-on counts through the same 7-day grace as the plan, then ends.
    late = START + MONTH + timedelta(days=1)
    assert entitlements.load(db, user, now=late).limit("questions") == 15 + 25
    after = START + MONTH + timedelta(days=7, minutes=1)
    assert entitlements.load(db, user, now=after).limit("questions") == 0 + 10  # Free.


# Top-ups -----------------------------------------------------------------------------------


def top_up(stripe: Stripe, intent: str, status: str = "paid") -> dict[str, Any]:
    return {"id": f"cs_{uuid4().hex[:8]}", "object": "checkout.session", "mode": "payment",
            "payment_status": status, "payment_intent": intent, "currency": "usd",
            "amount_total": 500, "customer": stripe.customer,
            "metadata": {"user_id": str(stripe.user), "kind": "top_up"}}  # fmt: skip


def left(db: Connection, user: UUID) -> int:
    found = db.execute("select private.available_credits(%s)", (user,)).fetchone()
    assert found is not None
    return int(found[0])


def test_a_paid_top_up_grants_10_credits_for_12_months_once(stripe: Stripe, db: Connection,
                                                           user: UUID) -> None:  # fmt: skip
    session = top_up(stripe, "pi_1")
    assert stripe.send("checkout.session.completed", session) == "processed"
    # A second event for the same payment (Stripe may send one per attempt) grants nothing more.
    assert stripe.send("checkout.session.completed", session) == "processed"
    assert left(db, user) == 10
    grant = db.execute(
        "select credits, expires_at - valid_from from credit_grants where user_id = %s",
        (user,),
    ).fetchone()
    assert grant is not None and grant[0] == 10
    assert timedelta(days=365) <= grant[1] <= timedelta(days=366)
    receipt = db.execute(
        "select amount_minor, status from invoices where provider_invoice_id = 'pi_1'"
    ).fetchone()
    assert receipt == (500, "paid")


def test_an_unpaid_top_up_grants_nothing(stripe: Stripe, db: Connection, user: UUID) -> None:
    assert stripe.send("checkout.session.completed", top_up(stripe, "pi_2", "unpaid")) == "ignored"
    assert left(db, user) == 0


@pytest.mark.parametrize("kind", ["charge.refunded", "charge.dispute.created"])
def test_a_refunded_or_disputed_top_up_can_no_longer_be_spent(
    stripe: Stripe, db: Connection, user: UUID, kind: str
) -> None:
    stripe.send("checkout.session.completed", top_up(stripe, "pi_3"))
    refund = {"id": "ch_1", "payment_intent": "pi_3", "refunded": True}
    assert stripe.send(kind, refund) == "processed"
    assert left(db, user) == 0
    assert db.execute(
        "select status from invoices where provider_invoice_id = 'pi_3'"
    ).fetchone() == ("refunded",)


def test_a_late_payment_on_an_ended_subscription_never_replaces_a_newer_plan(
    stripe: Stripe, db: Connection, user: UUID, billing: Settings
) -> None:
    stripe.send("customer.subscription.created", stripe.subscription("price_pro_m"))
    db.execute("update subscriptions set status = 'ended' where user_id = %s", (user,))
    newer = Stripe(db, billing, user)
    newer.clock = stripe.clock + 10
    newer.send("customer.subscription.created", newer.subscription("price_starter_m"))
    stripe.clock = newer.clock
    stripe.send("customer.subscription.updated", stripe.subscription("price_pro_m"))
    assert row(db, user)[0] == "starter"


def test_removed_extra_questions_end_with_their_period_and_the_sweep_pauses_the_rest(
    stripe: Stripe, db: Connection, user: UUID
) -> None:
    from kyro_api.billing import plans

    extra = [{"id": f"si_q_{uuid4().hex[:6]}", "price": {"id": "price_questions"}, "quantity": 1}]
    stripe.send("customer.subscription.created", stripe.subscription(extra=extra))
    shop = insert(db, "brands", user_id=user, domain=f"q{uuid4().hex[:8]}.example", name="Q",
                  status="active")  # fmt: skip
    for index in range(30):
        insert(db, "prompts", brand_id=shop, text=f"q{index}", normalized_text=f"q{index}",
               is_branded=False, source="user", status="active",
               activated_at=START - timedelta(days=40 - index))  # fmt: skip
    # The owner removes the add-on: Stripe's next event no longer lists it.
    stripe.send("customer.subscription.updated", stripe.subscription())
    assert plans.sweep(db, now=START + MONTH - timedelta(minutes=1)) == 0
    renewed = stripe.subscription(start=START + MONTH)
    stripe.send("customer.subscription.updated", renewed)
    # A renewal event that comes late never pauses paid questions: the add-on keeps the grace.
    assert plans.sweep(db, now=START + MONTH + timedelta(minutes=1)) == 0
    assert plans.sweep(db, now=START + MONTH + timedelta(days=7, minutes=1)) == 1
    paused = db.execute(
        "select count(*) from prompts where brand_id = %s and pause_reason = 'plan_limit'", (shop,)
    ).fetchone()
    assert paused == (15,)  # 30 questions, Starter's 15 without the add-on.


def test_extra_questions_added_again_in_the_same_period_keep_events_working(
    stripe: Stripe, db: Connection, user: UUID
) -> None:
    first = [{"id": f"si_a_{uuid4().hex[:6]}", "price": {"id": "price_questions"}, "quantity": 1}]
    stripe.send("customer.subscription.created", stripe.subscription(extra=first))
    stripe.send("customer.subscription.updated", stripe.subscription())  # Removed.
    again = [{"id": f"si_b_{uuid4().hex[:6]}", "price": {"id": "price_questions"}, "quantity": 1}]
    assert stripe.send("customer.subscription.updated", stripe.subscription(extra=again)) == (
        "processed"
    )
    rows = db.execute(
        "select provider_item_id from subscription_add_ons where user_id = %s "
        "and status <> 'ended'",
        (user,),
    ).fetchall()
    assert rows == [(again[0]["id"],)]
    # Later events for the subscription still apply (an upgrade here).
    assert stripe.send("customer.subscription.updated",
                       stripe.subscription("price_pro_m", extra=again)) == "processed"  # fmt: skip
    assert row(db, user)[0] == "pro"


def test_the_schedule_marker_in_the_event_survives_an_older_event_in_between(
    stripe: Stripe, db: Connection, user: UUID
) -> None:
    stripe.send("customer.subscription.created", stripe.subscription("price_pro_m"))
    # The route records the downgrade, then an unrelated update (sent before the change) clears it.
    db.execute("update subscriptions set scheduled_plan_id = 'starter' where user_id = %s", (user,))
    stripe.send("customer.subscription.updated", stripe.subscription("price_pro_m"))
    assert row(db, user)[2] is None
    lower = stripe.subscription("price_starter_m")
    lower["metadata"] |= {"kyro_scheduled_plan": "starter"}
    stripe.send("customer.subscription.updated", lower)
    assert row(db, user)[:3] == ("pro", "active", "starter")  # Still waits for the renewal.
    renewed = stripe.subscription("price_starter_m", start=START + MONTH)
    renewed["metadata"] |= {"kyro_scheduled_plan": "starter"}
    stripe.send("customer.subscription.updated", renewed)
    assert row(db, user)[:3] == ("starter", "active", None)


def test_a_switch_now_marker_applies_the_lower_plan_at_once(
    stripe: Stripe, db: Connection, user: UUID
) -> None:
    stripe.send("customer.subscription.created", stripe.subscription("price_pro_m"))
    db.execute("update subscriptions set scheduled_plan_id = 'starter' where user_id = %s", (user,))
    lower = stripe.subscription("price_starter_m")
    lower["metadata"] |= {"kyro_scheduled_plan": "none"}
    stripe.send("customer.subscription.updated", lower)
    assert row(db, user)[:3] == ("starter", "active", None)


def test_a_deletion_seen_first_is_never_revived_by_a_late_active_event(
    stripe: Stripe, db: Connection, user: UUID
) -> None:
    active = stripe.subscription("price_pro_m")
    created = stripe.clock + 1
    stripe.clock += 5
    gone = stripe.subscription("price_pro_m", status="canceled")
    assert stripe.send("customer.subscription.deleted", gone) == "processed"
    deleted_at = stripe.clock
    stripe.send("customer.subscription.created", active, created=created)
    assert plan(db, user) == ("free", "free")
    # The same second as the deletion is not enough either: cancellation is final.
    stripe.send("customer.subscription.updated", active, created=deleted_at)
    assert plan(db, user) == ("free", "free")


def test_a_delayed_top_up_payment_grants_once(stripe: Stripe, db: Connection,
                                              user: UUID) -> None:  # fmt: skip
    intent7 = f"pi_{uuid4().hex[:10]}"
    assert stripe.send("checkout.session.completed", top_up(stripe, intent7, "unpaid")) == "ignored"
    paid = top_up(stripe, intent7)
    assert stripe.send("checkout.session.async_payment_succeeded", paid) == "processed"
    assert stripe.send("checkout.session.async_payment_succeeded", paid) == "processed"
    assert left(db, user) == 10


def test_a_partial_refund_keeps_the_credits(stripe: Stripe, db: Connection, user: UUID) -> None:
    intent8 = f"pi_{uuid4().hex[:10]}"
    stripe.send("checkout.session.completed", top_up(stripe, intent8))
    partial = {"id": "ch_x", "payment_intent": intent8, "refunded": False, "amount_refunded": 100}
    assert stripe.send("charge.refunded", partial) == "ignored"
    assert left(db, user) == 10
    full = {"id": "ch_x", "payment_intent": intent8, "refunded": True, "amount_refunded": 500}
    assert stripe.send("charge.refunded", full) == "processed"
    assert left(db, user) == 0
