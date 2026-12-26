"""Plan & billing actions (API-20, API-42 to API-45, FR-10.5, FR-10.6, FR-10.10, FR-10.16, D-074).

These routes only ask the payment provider for a change. The account's plan, credits and add-ons
change when the provider's signed event arrives (billing.stripe_handlers), or when the customer
comes back and Kyro reads the payment from the provider itself (D-109, D-134). The one exception is
a scheduled downgrade, which Kyro records first so that the event that follows is not taken for a
"switch now".

Stripe runs in test mode only; the screen says so (`test_mode` below).
"""

import time
from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID, uuid4

import psycopg
import structlog
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from kyro_api.auth import CurrentUser
from kyro_api.billing import catalog, pkr, stripe_handlers  # noqa: F401 - registers the handlers
from kyro_api.billing.events import Incoming
from kyro_api.billing.handlers import STRIPE
from kyro_api.billing.safepay import SafepayClient, SafepayError
from kyro_api.billing.stripe import BillingNotReadyError, StripeClient, StripeError
from kyro_api.billing.webhooks import get_safepay
from kyro_api.db import Database
from kyro_api.entitlements import Rights
from kyro_api.errors import problem, responses
from kyro_api.settings import Settings, get_settings

log = structlog.stdlib.get_logger(__name__)
router = APIRouter(prefix="/api/billing", tags=["billing"])

Currency = Literal["USD", "PKR"]
Period = Literal["month", "year"]
PaidPlan = Literal["starter", "pro", "agency"]


def get_stripe(settings: Annotated[Settings, Depends(get_settings)]) -> StripeClient | None:
    try:
        return StripeClient(settings)
    except BillingNotReadyError as error:
        log.warning("billing_not_ready", reason=error.code)
        return None


StripeDep = Annotated[StripeClient | None, Depends(get_stripe)]
SafepayDep = Annotated[SafepayClient | None, Depends(get_safepay)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


def _require(stripe: StripeClient | None) -> StripeClient:
    if stripe is None:
        raise problem(503, "payments_not_set_up", "Payments are not set up yet.")
    return stripe


def _failed(error: StripeError) -> Exception:
    if error.declined:
        return problem(402, "payment_declined",
                       "Your payment did not go through. Your plan is unchanged.")  # fmt: skip
    return problem(502, error.code, "The payment service did not answer. Nothing was charged.")


# The request may or may not have reached Stripe: what Kyro recorded stays, and the event that
# follows (or does not) settles it.
_UNKNOWN_OUTCOME = frozenset({"stripe_unreachable", "stripe_bad_answer"})


def _pkr_closed() -> Exception:
    return problem(409, "pkr_not_open", "PKR payments are not open yet. Choose USD for now.")


# State -------------------------------------------------------------------------------------


class Subscription(BaseModel):
    plan_id: str
    status: str
    provider: str | None
    currency: str | None
    period: str | None
    current_period_end: datetime
    cancel_at_period_end: bool
    scheduled_plan_id: str | None


class Invoice(BaseModel):
    issued_at: datetime
    number: str | None
    description: str | None
    currency: str
    amount_minor: int
    tax_minor: int
    status: str
    hosted_url: str | None
    pdf_url: str | None


class ExtraQuestions(BaseModel):
    quantity: int
    status: str
    current_period_end: datetime


class Billing(BaseModel):
    test_mode: bool  # Shown on screen while true (D-074).
    usd_open: bool
    pkr_open: bool
    subscription: Subscription | None
    extra_questions: list[ExtraQuestions]
    invoices: list[Invoice]
    has_customer: bool


@router.get("", operation_id="getBilling", responses=responses(401, 403))
def get_billing(
    user: CurrentUser, connection: Database, settings: SettingsDep, stripe: StripeDep,
    safepay: SafepayDep,
) -> Billing:  # fmt: skip
    """FR-10.10: what the provider's events have recorded. Every number comes from a stored row."""
    sub = connection.execute(
        "select plan_id, status, provider, currency, period, current_period_end, "
        "cancel_at_period_end, scheduled_plan_id from subscriptions "
        "where user_id = %s and status <> 'ended'",
        (user,),
    ).fetchone()
    names = list(Subscription.model_fields)
    invoices = connection.execute(
        "select issued_at, number, description, currency, amount_minor, tax_minor, status, "
        "hosted_url, pdf_url from invoices where user_id = %s order by issued_at desc limit 24",
        (user,),
    ).fetchall()
    extra = connection.execute(
        "select quantity, status, current_period_end from subscription_add_ons "
        "where user_id = %s and add_on_id = %s and status <> 'ended' "
        "and current_period_end > now()",
        (user, catalog.EXTRA_QUESTIONS),
    ).fetchall()
    customer = connection.execute(
        "select 1 from billing_customers where user_id = %s and provider = 'stripe'", (user,)
    ).fetchone()
    usd = stripe is not None and bool(catalog.price_id(settings, "starter", "month"))
    return Billing(
        test_mode=not settings.billing_live_mode,
        usd_open=usd,
        pkr_open=safepay is not None,  # SAFEPAY_ENABLED, sandbox only (D-075, D-109).
        subscription=Subscription(**dict(zip(names, sub, strict=True))) if sub else None,
        extra_questions=[
            ExtraQuestions(quantity=q, status=s, current_period_end=e) for q, s, e in extra
        ],
        invoices=[Invoice(**dict(zip(Invoice.model_fields, row, strict=True))) for row in invoices],
        has_customer=customer is not None,
    )


# Checkout ----------------------------------------------------------------------------------


class CheckoutRequest(BaseModel):
    plan: PaidPlan
    period: Period
    currency: Currency


class Redirect(BaseModel):
    url: str


_ORDER_REFUSALS = {
    "already_subscribed": "You already have a plan paid in USD. Change it there instead.",
    "change_at_renewal": "Choose this when your paid period ends.",
    "no_change": "There is nothing to pay for this change.",
}


def _pay_in_pkr(client: SafepayClient | None, connection: Database, settings: Settings, user: UUID,
                *, plan: str | None, period: str) -> Redirect:  # fmt: skip
    """D-109: records an order priced from the `prices` table and opens Safepay's hosted page."""
    if client is None:
        raise _pkr_closed()
    try:
        tracker = pkr.create_order(connection, client, user, plan=plan, period=period)
        url = client.checkout_url(
            tracker,
            redirect_url=f"{settings.site_url}/settings/safepay",
            cancel_url=f"{settings.site_url}/settings?tab=billing&currency=PKR",
        )
    except ValueError as error:
        code = str(error)
        raise problem(409, code, _ORDER_REFUSALS.get(code, "This can't be paid now.")) from None
    except SafepayError as error:
        message = "The payment service did not answer. Nothing was charged."
        raise problem(502, error.code, message) from None
    return Redirect(url=url)


def _customer(connection: Database, user: UUID) -> dict[str, Any]:
    row = connection.execute(
        "select customer_id from billing_customers where user_id = %s and provider = 'stripe'",
        (user,),
    ).fetchone()
    if row:
        return {"customer": row[0]}
    email = connection.execute("select email from auth.users where id = %s", (user,)).fetchone()
    return {"customer_email": email[0]} if email and email[0] else {}


def _current(connection: Database, user: UUID) -> tuple[Any, ...] | None:
    row = connection.execute(
        "select id, plan_id, period, status, provider, provider_subscription_id, "
        "scheduled_plan_id, current_period_start from subscriptions "
        "where user_id = %s and status <> 'ended'",
        (user,),
    ).fetchone()
    return tuple(row) if row else None


def _on_sale(connection: Database, settings: Settings, plan: str) -> None:
    if not settings.billing_live_mode:
        return  # Test mode: every paid plan can be tried (D-077).
    row = connection.execute("select on_sale from plans where id = %s", (plan,)).fetchone()
    if not (row and row[0]):
        raise problem(409, "not_on_sale", "This plan is not on sale yet.")


def _stripe_return(settings: Settings) -> str:
    """Stripe puts the session's ID in the braces when it sends the customer back."""
    return f"{settings.site_url}/settings/stripe?session={{CHECKOUT_SESSION_ID}}"


@router.post("/checkout", operation_id="startCheckout",
             responses=responses(400, 401, 403, 409, 502, 503))  # fmt: skip
def start_checkout(
    body: CheckoutRequest, user: CurrentUser, connection: Database, settings: SettingsDep,
    stripe: StripeDep, safepay: SafepayDep,
) -> Redirect:  # fmt: skip
    """API-42. Opens Stripe Checkout, or Safepay's page for PKR. Nothing changes until the provider
    confirms the payment."""
    if body.currency == "PKR":
        _on_sale(connection, settings, body.plan)
        return _pay_in_pkr(safepay, connection, settings, user, plan=body.plan, period=body.period)
    client = _require(stripe)
    current = _current(connection, user)
    if current and current[4] is not None:
        raise problem(409, "already_subscribed", "You already have a plan. Change it instead.")
    _on_sale(connection, settings, body.plan)
    price = catalog.price_id(settings, body.plan, body.period)
    if price is None:
        raise problem(503, "payments_not_set_up", "Payments are not set up yet.")
    back = f"{settings.site_url}/settings?tab=billing"
    values: dict[str, Any] = {
        "mode": "subscription",
        "line_items": [{"price": price, "quantity": 1}],
        "success_url": _stripe_return(settings),
        "cancel_url": back,
        "client_reference_id": str(user),
        "metadata": {"user_id": str(user)},
        "subscription_data": {"metadata": {"user_id": str(user)}},
        "automatic_tax": {"enabled": settings.stripe_tax_enabled},
        **_customer(connection, user),
    }
    try:
        # A new session for each click: a session charges nothing until the customer pays on it,
        # and Stripe lets one subscription start per customer checkout.
        session = client.post("/v1/checkout/sessions", values, key=f"checkout:{uuid4()}")
    except StripeError as error:
        raise _failed(error) from None
    return Redirect(url=str(session.get("url")))


class StripeReturn(BaseModel):
    session: Annotated[str, Field(pattern=r"^cs_[A-Za-z0-9_]{1,200}$")]


class StripeOutcome(BaseModel):
    status: Literal["open", "paid"]
    kind: Literal["plan", "top_up"]


@router.post("/stripe/confirm", operation_id="confirmStripe",
             responses=responses(400, 401, 403, 404, 502, 503))  # fmt: skip
def confirm_stripe(
    body: StripeReturn, user: CurrentUser, connection: Database, settings: SettingsDep,
    stripe: StripeDep,
) -> StripeOutcome:  # fmt: skip
    """D-134: the customer is back from Stripe's page. The session ID only says where to look: Kyro
    reads the payment from Stripe and applies it with the webhook's own handlers, so the plan is
    right at once, and also when the webhook is late or lost. Applying it twice changes nothing."""
    client = _require(stripe)
    missing = problem(404, "order_not_found", "We can't find this payment.")
    try:
        session = client.get(f"/v1/checkout/sessions/{body.session}")
        if session.get("client_reference_id") != str(user):
            raise missing
        kind: Literal["plan", "top_up"] = (
            "plan" if session.get("mode") == "subscription" else "top_up"
        )
        if session.get("status") != "complete" or session.get("payment_status") == "unpaid":
            return StripeOutcome(status="open", kind=kind)
        found: list[tuple[str, dict[str, Any]]] = [("checkout.session.completed", session)]
        read_at = int(time.time())  # Before the read: an event made after it is newer.
        if kind == "plan":
            subscription = client.get(
                f"/v1/subscriptions/{session.get('subscription')}", {"expand": ["latest_invoice"]}
            )
            found.append(("customer.subscription.updated", subscription))
            invoice = subscription.get("latest_invoice")
            if isinstance(invoice, dict) and invoice.get("status") == "paid":
                found.append(("invoice.paid", invoice))
    except StripeError as error:
        if error.code == "stripe_refused_request":
            raise missing from None  # Stripe does not know this session.
        raise problem(502, "stripe_unconfirmed",
                      "We could not confirm this payment with Stripe yet.") from None  # fmt: skip
    try:
        with connection.transaction():
            for name, payload in found:
                event = Incoming("stripe", body.session, name, client.livemode, payload, read_at)
                STRIPE[name](connection, event, settings)
    except psycopg.errors.UniqueViolation:
        # The webhook stored the same payment at this moment.
        log.info("stripe_confirm_met_webhook")
    except ValueError:
        log.error("stripe_confirm_failed")
        raise problem(502, "stripe_unconfirmed",
                      "We could not confirm this payment with Stripe yet.") from None  # fmt: skip
    return StripeOutcome(status="paid", kind=kind)


class SafepayReturn(BaseModel):
    tracker: Annotated[str, Field(pattern=r"^track_[A-Za-z0-9_-]{1,100}$")]


class SafepayOutcome(BaseModel):
    # "stale": paid after the account changed, so it bought nothing; the team refunds it.
    status: Literal["open", "paid", "failed", "reversed", "stale"]


@router.post("/safepay/confirm", operation_id="confirmSafepay",
             responses=responses(400, 401, 403, 404, 409, 502))  # fmt: skip
def confirm_safepay(
    body: SafepayReturn, user: CurrentUser, connection: Database, safepay: SafepayDep
) -> SafepayOutcome:
    """D-109: the customer is back from Safepay's page. The tracker only says which order to look
    at: Kyro reads the payment from Safepay and applies it once, as the webhook does."""
    if safepay is None:
        raise _pkr_closed()
    mine = "select status from payment_orders where tracker = %s and user_id = %s"
    if connection.execute(mine, (body.tracker, user)).fetchone() is None:
        raise problem(404, "order_not_found", "We can't find this payment.")
    try:
        with connection.transaction():
            pkr.apply(connection, safepay, body.tracker)
    except (SafepayError, ValueError):
        # Unreachable, or an amount that is not the order's (logged there for the team).
        raise problem(502, "safepay_unconfirmed",
                      "We could not confirm this payment with Safepay yet.") from None  # fmt: skip
    row = connection.execute(mine, (body.tracker, user)).fetchone()
    assert row is not None  # noqa: S101 - read above, and orders are never deleted alone
    return SafepayOutcome(status=row[0])


# Plan changes ------------------------------------------------------------------------------


class PlanChange(BaseModel):
    plan: PaidPlan
    period: Period
    when: Literal["now", "period_end"] = "now"
    keep_brand_id: UUID | None = None  # The brand that stays live after a downgrade.


class ChangeAccepted(BaseModel):
    # "pending": the provider is charging; the plan changes on its event. "scheduled": a downgrade
    # on the next billing date.
    status: Literal["pending", "scheduled"]


def _stripe_subscription(connection: Database, user: UUID) -> tuple[Any, ...]:
    current = _current(connection, user)
    if current is None or current[4] != "stripe":
        raise problem(409, "no_subscription", "Choose a plan first.")
    if current[3] != "active":
        raise problem(409, "payment_overdue", "Pay the overdue invoice before changing plans.")
    return current


def _plan_item(client: StripeClient, settings: Settings, subscription: str) -> tuple[str, str]:
    """Stripe's own plan item and the price it holds now."""
    found = client.get(f"/v1/subscriptions/{subscription}")
    for item in (found.get("items") or {}).get("data") or []:
        price = item.get("price") or {}
        price_id = price.get("id") if isinstance(price, dict) else price
        kind = catalog.item_of(settings, price_id)
        if kind and kind.kind == "plan":
            return str(item["id"]), str(price_id)
    raise StripeError("stripe_subscription_without_plan")


def _rank(connection: Database, plan: str) -> int:
    row = connection.execute("select rank from plans where id = %s", (plan,)).fetchone()
    assert row is not None  # noqa: S101 - PaidPlan names only known plans
    return int(row[0])


def _own_brand(connection: Database, user: UUID, brand: UUID | None) -> UUID | None:
    if brand is None:
        return None
    found = connection.execute(
        "select 1 from brands where id = %s and user_id = %s and archived_at is null",
        (brand, user),
    ).fetchone()
    if not found:
        raise problem(404, "brand_not_found", "We can't find this brand.")
    return brand


@router.post("/change-plan", operation_id="changePlan",
             responses=responses(400, 401, 402, 403, 404, 409, 502, 503))  # fmt: skip
def change_plan(
    body: PlanChange, user: CurrentUser, connection: Database, settings: SettingsDep,
    stripe: StripeDep,
) -> ChangeAccepted:  # fmt: skip
    """API-43, Algorithm 15. Upgrade: at once, prorated, charged now; the plan changes when Stripe
    confirms the payment. Downgrade: on the next billing date, or now with no refund."""
    client = _require(stripe)
    sub_id, plan, period, _, _, provider_id, scheduled, _ = _stripe_subscription(connection, user)
    target_rank, current_rank = _rank(connection, body.plan), _rank(connection, plan)
    if (body.plan, body.period) == (plan, period):
        raise problem(409, "no_change", "This is your plan already.")
    upgrade = target_rank > current_rank or (target_rank == current_rank and body.period == "year")
    if not upgrade and body.period != period:
        # D-074: Stripe would bill the new interval at once and reset the date.
        raise problem(409, "period_change_at_renewal",
                      "To pay monthly instead of yearly, cancel and choose monthly when the year "
                      "ends.")  # fmt: skip
    if upgrade:
        _on_sale(connection, settings, body.plan)
    price = catalog.price_id(settings, body.plan, body.period)
    if price is None:
        raise problem(503, "payments_not_set_up", "Payments are not set up yet.")
    keep = _own_brand(connection, user, body.keep_brand_id)
    later = not upgrade and body.when == "period_end"
    previous = connection.execute(
        "select keep_brand_id from subscriptions where id = %s", (sub_id,)
    ).fetchone()
    # Recorded before Stripe is asked; the same intent also travels in the change's own metadata,
    # which the handler reads first, so no other event can lose it (D-074).
    connection.execute(
        "update subscriptions set scheduled_plan_id = %s, keep_brand_id = %s where id = %s",
        (body.plan if later else None, keep, sub_id),
    )
    marker = body.plan if later else catalog.NOT_SCHEDULED
    lower_price = catalog.price_id(settings, scheduled, period) if scheduled else None
    paid_price = catalog.price_id(settings, plan, period)
    restored = False

    def put(item: str, to: str | None, mark: str, key: str) -> None:
        if to is None:
            raise StripeError("stripe_price_missing")
        client.post(f"/v1/subscriptions/{provider_id}", {
            "items": [{"id": item, "price": to}], "proration_behavior": "none",
            "metadata": {catalog.SCHEDULE_KEY: mark},
        }, key=f"{key}:{provider_id}:{uuid4()}")  # fmt: skip

    def undo_restore(item: str) -> None:
        # The upgrade did not happen: the scheduled downgrade goes back as it was. If even that
        # fails, the customer is told the downgrade was cancelled, never "unchanged".
        try:
            put(item, lower_price, str(scheduled), "reschedule")
        except StripeError:
            connection.execute(
                "update subscriptions set scheduled_plan_id = null where id = %s", (sub_id,)
            )
            raise problem(402, "payment_declined_schedule_cancelled",
                          "Your payment did not go through. Your plan is unchanged, but the "
                          "scheduled downgrade was cancelled: schedule it again if you still "
                          "want it.") from None  # fmt: skip

    try:
        item, held = _plan_item(client, settings, provider_id)
        if upgrade and scheduled is not None and held == lower_price:
            # Stripe's item holds the scheduled, lower price. Put the paid price back first, with
            # no proration, so the upgrade credits what was really paid. Decided from Stripe's own
            # state, so a second click (the item already upgraded) restores nothing.
            put(item, paid_price, catalog.NOT_SCHEDULED, "restore")
            restored = True
        values: dict[str, Any] = {
            "items": [{"id": item, "price": price}],
            "metadata": {"user_id": str(user), catalog.SCHEDULE_KEY: marker},
        }
        if upgrade:
            values |= {"proration_behavior": "always_invoice",
                       "payment_behavior": "pending_if_incomplete"}  # fmt: skip
        else:
            values |= {"proration_behavior": "none"}  # The paid period is kept, not refunded.
        # A new key each time: the request sets a price, so repeating it charges nothing more,
        # while a reused key would replay Stripe's earlier answer (a decline, say) for 24 hours.
        answer = client.post(f"/v1/subscriptions/{provider_id}", values, key=f"plan:{uuid4()}")
    except StripeError as error:
        if restored and error.code not in _UNKNOWN_OUTCOME:
            undo_restore(item)
        if error.code not in _UNKNOWN_OUTCOME:
            # Stripe refused: nothing changed there, so nothing is kept here.
            connection.execute(
                "update subscriptions set scheduled_plan_id = %s, keep_brand_id = %s where id = %s",
                (scheduled, previous[0] if previous else None, sub_id),
            )
        raise _failed(error) from None
    if upgrade and answer.get("pending_update"):
        # pending_if_incomplete: the payment failed or needs the customer; nothing changed.
        connection.execute(
            "update subscriptions set scheduled_plan_id = %s, keep_brand_id = %s where id = %s",
            (scheduled, previous[0] if previous else None, sub_id),
        )
        if restored:
            undo_restore(item)
        raise problem(402, "payment_declined",
                      "Your payment did not go through. Your plan is unchanged.")  # fmt: skip
    log.info("plan_change_requested", upgrade=upgrade, when=body.when)
    return ChangeAccepted(status="scheduled" if later else "pending")


@router.delete("/scheduled-change", operation_id="undoScheduledChange", status_code=204,
               responses=responses(401, 403, 409, 502, 503))  # fmt: skip
def undo_scheduled_change(
    user: CurrentUser, connection: Database, settings: SettingsDep, stripe: StripeDep
) -> None:
    """FR-10.10: Undo. The next invoice goes back to the current plan's price."""
    client = _require(stripe)
    sub_id, plan, period, _, _, provider_id, scheduled, _ = _stripe_subscription(connection, user)
    if scheduled is None:
        return
    price = catalog.price_id(settings, plan, period)
    if price is None:
        raise problem(503, "payments_not_set_up", "Payments are not set up yet.")
    try:
        item, _ = _plan_item(client, settings, provider_id)
        client.post(f"/v1/subscriptions/{provider_id}",
                    {"items": [{"id": item, "price": price}], "proration_behavior": "none",
                     "metadata": {catalog.SCHEDULE_KEY: catalog.NOT_SCHEDULED}},
                    key=f"undo:{provider_id}:{scheduled}:{uuid4()}")  # fmt: skip
    except StripeError as error:
        raise _failed(error) from None
    connection.execute("update subscriptions set scheduled_plan_id = null where id = %s", (sub_id,))


@router.post("/cancel", operation_id="cancelPlan", status_code=204,
             responses=responses(401, 403, 409, 502, 503))  # fmt: skip
def cancel_plan(user: CurrentUser, connection: Database, stripe: StripeDep) -> None:
    """FR-10.6: access lasts to the end of the paid period, then Free. No fee."""
    _set_cancel(user, connection, stripe, cancel=True)


@router.delete("/cancel", operation_id="keepPlan", status_code=204,
               responses=responses(401, 403, 409, 502, 503))  # fmt: skip
def keep_plan(user: CurrentUser, connection: Database, stripe: StripeDep) -> None:
    _set_cancel(user, connection, stripe, cancel=False)


def _set_cancel(user: UUID, connection: Database, stripe: StripeClient | None, *,
                cancel: bool) -> None:  # fmt: skip
    client = _require(stripe)
    current = _current(connection, user)
    if current is None or current[4] != "stripe":
        raise problem(409, "no_subscription", "There is no paid plan to cancel.")
    try:
        client.post(f"/v1/subscriptions/{current[5]}", {"cancel_at_period_end": cancel},
                    key=f"cancel:{current[5]}:{cancel}:{uuid4()}")  # fmt: skip
    except StripeError as error:
        raise _failed(error) from None


@router.post("/portal", operation_id="openBillingPortal",
             responses=responses(401, 403, 409, 502, 503))  # fmt: skip
def open_portal(
    user: CurrentUser, connection: Database, settings: SettingsDep, stripe: StripeDep
) -> Redirect:
    """Cards and invoices in Stripe's Customer Portal (FR-10.5)."""
    client = _require(stripe)
    customer = _customer(connection, user).get("customer")
    if customer is None:
        raise problem(409, "no_customer", "There is no payment method yet.")
    try:
        session = client.post(
            "/v1/billing_portal/sessions",
            {"customer": customer, "return_url": f"{settings.site_url}/settings?tab=billing"},
            key=f"portal:{uuid4()}",
        )
    except StripeError as error:
        raise _failed(error) from None
    return Redirect(url=str(session.get("url")))


# Add-ons -----------------------------------------------------------------------------------


class TopUpRequest(BaseModel):
    currency: Currency


def _paid_plan(rights: Rights) -> None:
    """FR-10.16: add-ons are for paid plans, not Free, a trial or an unpaid grace period."""
    if rights.plan.rank == 0 or rights.source != "subscription":
        cheapest = next(p for p in rights.catalog if p.rank > 0)
        raise problem(402, "plan_required", "Add-ons start on a paid plan.",
                      required_plan=cheapest.id)  # fmt: skip


@router.post("/topup", operation_id="buyTopUp",
             responses=responses(401, 402, 403, 409, 502, 503))  # fmt: skip
def buy_top_up(
    body: TopUpRequest, user: CurrentUser, rights: Rights, connection: Database,
    settings: SettingsDep, stripe: StripeDep, safepay: SafepayDep,
) -> Redirect:  # fmt: skip
    """API-44. 10 credits, valid 12 months, granted when the provider confirms the payment."""
    _paid_plan(rights)
    if body.currency == "PKR":
        return _pay_in_pkr(safepay, connection, settings, user, plan=None, period="once")
    client = _require(stripe)
    price = catalog.price_id(settings, catalog.TOP_UP, "once")
    if price is None:
        raise problem(503, "payments_not_set_up", "Payments are not set up yet.")
    back = f"{settings.site_url}/settings?tab=billing"
    metadata = {"user_id": str(user), "kind": "top_up"}
    try:
        session = client.post("/v1/checkout/sessions", {
            "mode": "payment", "line_items": [{"price": price, "quantity": 1}],
            "success_url": _stripe_return(settings), "cancel_url": back,
            "client_reference_id": str(user), "metadata": metadata,
            "payment_intent_data": {"metadata": metadata},
            "automatic_tax": {"enabled": settings.stripe_tax_enabled},
            **_customer(connection, user),
        }, key=f"topup:{uuid4()}")  # fmt: skip
    except StripeError as error:
        raise _failed(error) from None
    return Redirect(url=str(session.get("url")))


class ExtraQuestionsRequest(BaseModel):
    quantity: Literal[0, 1]  # 0 removes the add-on at the end of the period.


@router.post("/addons", operation_id="setExtraQuestions", status_code=202,
             responses=responses(401, 402, 403, 409, 502, 503))  # fmt: skip
def set_extra_questions(
    body: ExtraQuestionsRequest, user: CurrentUser, rights: Rights, connection: Database,
    settings: SettingsDep, stripe: StripeDep,
) -> ChangeAccepted:  # fmt: skip
    """API-45. 25 extra questions a month. Added now with a prorated charge; removed with no refund,
    kept to the end of the paid period, then questions above the limit are paused."""
    _paid_plan(rights)
    client = _require(stripe)
    _, _, _, _, _, provider_id, _, _ = _stripe_subscription(connection, user)
    price = catalog.price_id(settings, catalog.EXTRA_QUESTIONS, "month")
    if price is None:
        raise problem(503, "payments_not_set_up", "Payments are not set up yet.")
    try:
        found = client.get(f"/v1/subscriptions/{provider_id}")
        items = [
            item for item in (found.get("items") or {}).get("data") or []
            if (item.get("price") or {}).get("id") == price
        ]  # fmt: skip
        if body.quantity == 1 and not items:
            # One key per subscription and minute: a double click adds once, and a retry after a
            # declined card (a minute later) is a new request, not Stripe's cached decline.
            minute = int(time.time() // 60)
            paid = connection.execute(
                "select 1 from subscription_add_ons where user_id = %s and add_on_id = %s "
                "and status <> 'ended' and current_period_end > now()",
                (user, catalog.EXTRA_QUESTIONS),
            ).fetchone()
            # Removed earlier in this period but already paid to its end: added back with no
            # charge now; the next invoice bills it as usual.
            charge = {"proration_behavior": "none"} if paid else {
                "proration_behavior": "always_invoice",
                "payment_behavior": "pending_if_incomplete",
            }  # fmt: skip
            answer = client.post("/v1/subscription_items", {
                "subscription": provider_id, "price": price, "quantity": 1, **charge,
            }, key=f"addon:{provider_id}:add:{minute}")  # fmt: skip
            if answer.get("pending_update"):
                raise StripeError("payment_declined", status=402, declined=True)
        elif body.quantity == 0 and items:
            client.delete(f"/v1/subscription_items/{items[0]['id']}",
                          {"proration_behavior": "none"},
                          key=f"addon:{provider_id}:{items[0]['id']}:remove")  # fmt: skip
    except StripeError as error:
        raise _failed(error) from None
    return ChangeAccepted(status="pending")
