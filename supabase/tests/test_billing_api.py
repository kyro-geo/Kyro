"""Plan & billing actions against a recorded fake Stripe (API-42 to API-45, FR-10.5, FR-10.6,
FR-10.16, FT-49, IT-07, D-074). The routes only ask Stripe; the plan changes on its event
(test_stripe_events.py). Nothing here reaches Stripe."""

from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import parse_qs
from uuid import UUID, uuid4

import httpx2
import psycopg
import pytest
from fastapi.testclient import TestClient
from kyro_api.billing import routes
from kyro_api.billing.stripe import StripeClient
from kyro_api.settings import Settings
from pydantic import SecretStr
from seed import insert
from test_brands_api import code, login
from test_stripe_events import PRICES

Connection = psycopg.Connection[Any]
NOW = datetime.now(UTC)


class FakeStripe:
    """Answers like Stripe and records each call with its form values."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str, dict[str, list[str]], str | None]] = []
        self.items = [{"id": "si_plan", "price": {"id": "price_starter_m"}}]
        self.pending = False
        self.decline = False
        self.objects: dict[str, dict[str, Any]] = {}  # Read by path, before the answers below.

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        form = parse_qs(request.content.decode()) if request.content else {}
        path = request.url.path
        self.calls.append((request.method, path, form, request.headers.get("idempotency-key")))
        if self.decline:
            return httpx2.Response(402, json={"error": {"type": "card_error"}})
        if request.method == "GET" and path in self.objects:
            return httpx2.Response(200, json=self.objects[path])
        if path == "/v1/checkout/sessions":
            url = "https://checkout.stripe.com/c/cs_1"
            return httpx2.Response(200, json={"id": "cs_1", "livemode": False, "url": url})
        if path == "/v1/billing_portal/sessions":
            return httpx2.Response(200, json={"url": "https://billing.stripe.com/p/s"})
        if path.startswith("/v1/subscriptions/") and request.method == "GET":
            return httpx2.Response(200, json={"id": "sub_1", "livemode": False,
                                              "items": {"data": self.items}})  # fmt: skip
        if path.startswith(("/v1/subscriptions/", "/v1/subscription_items")):
            body = {"id": "sub_1", "livemode": False, "pending_update": None}
            if self.pending:
                body["pending_update"] = {"expires_at": 1}
            return httpx2.Response(200, json=body)
        return httpx2.Response(404, json={"error": {"type": "invalid_request_error"}})

    def posts(self, path: str) -> list[dict[str, list[str]]]:
        return [form for method, p, form, _ in self.calls if p == path and method == "POST"]


@pytest.fixture
def fake() -> FakeStripe:
    return FakeStripe()


@pytest.fixture
def billing_api(api: TestClient, settings: Settings, fake: FakeStripe) -> TestClient:
    settings.stripe_secret_key = SecretStr("sk_test_fake")
    settings.stripe_price_ids = PRICES
    client = StripeClient(settings, transport=httpx2.MockTransport(fake))
    api.app.dependency_overrides[routes.get_stripe] = lambda: client  # type: ignore[attr-defined]
    return api


def user_of(headers: dict[str, str]) -> UUID:
    import jwt

    claims = jwt.decode(headers["Authorization"][7:], options={"verify_signature": False})
    return UUID(claims["sub"])


def subscribe(db: Connection, user: UUID, plan: str = "starter", period: str = "month",
              status: str = "active") -> UUID:  # fmt: skip
    return insert(db, "subscriptions", user_id=user, plan_id=plan, provider="stripe",
                  provider_subscription_id=f"sub_{user.hex[:10]}", currency="USD",
                  period=period, status=status,
                  past_due_since=NOW if status == "past_due" else None,
                  current_period_start=NOW - timedelta(days=3),
                  current_period_end=NOW + timedelta(days=27))  # fmt: skip


def scheduled(db: Connection, user: UUID) -> tuple[Any, ...]:
    row = db.execute(
        "select plan_id, scheduled_plan_id from subscriptions where user_id = %s "
        "and status <> 'ended'",
        (user,),
    ).fetchone()
    assert row is not None
    return tuple(row)


# Checkout ----------------------------------------------------------------------------------


def test_checkout_opens_stripe_and_changes_nothing_yet(
    billing_api: TestClient, db: Connection, fake: FakeStripe
) -> None:
    headers = login(db)
    body = {"plan": "pro", "period": "year", "currency": "USD"}
    response = billing_api.post("/api/billing/checkout", json=body, headers=headers)
    assert response.status_code == 200
    assert response.json()["url"] == "https://checkout.stripe.com/c/cs_1"
    form = fake.posts("/v1/checkout/sessions")[0]
    user = str(user_of(headers))
    assert form["mode"] == ["subscription"]
    assert form["success_url"][0].endswith("/settings/stripe?session={CHECKOUT_SESSION_ID}")
    assert form["line_items[0][price]"] == ["price_pro_y"]  # The amount is Stripe's price.
    assert form["metadata[user_id]"] == [user]
    assert form["subscription_data[metadata][user_id]"] == [user]
    assert form["automatic_tax[enabled]"] == ["false"]
    assert form["customer_email"] == [f"{user}@example.test"]
    state = billing_api.get("/api/billing", headers=headers).json()
    assert state["subscription"] is None and state["test_mode"] is True


def paid_session(fake: FakeStripe, user: UUID, **values: Any) -> None:
    """A finished Pro checkout, as Stripe answers when it is read."""
    start = int(NOW.timestamp())
    item = {"id": "si_pro", "price": {"id": "price_pro_m"}, "quantity": 1,
            "current_period_start": start, "current_period_end": start + 31 * 86400}  # fmt: skip
    meta = {"user_id": str(user)}
    fake.objects["/v1/checkout/sessions/cs_test_1"] = {
        "id": "cs_test_1", "livemode": False, "mode": "subscription", "status": "complete",
        "payment_status": "paid", "client_reference_id": str(user), "metadata": meta,
        "customer": f"cus_{user.hex[:10]}", "subscription": "sub_1",
    } | values  # fmt: skip
    fake.objects["/v1/subscriptions/sub_1"] = {
        "id": f"sub_{user.hex[:12]}", "livemode": False, "status": "active", "metadata": meta,
        "customer": f"cus_{user.hex[:10]}", "items": {"data": [item]},
        "latest_invoice": {"id": f"in_{user.hex[:12]}", "status": "paid", "currency": "usd",
                           "amount_paid": 4900, "created": start,
                           "customer": f"cus_{user.hex[:10]}"},
    }  # fmt: skip


def confirm(api: TestClient, headers: dict[str, str]) -> Any:
    body = {"session": "cs_test_1"}
    return api.post("/api/billing/stripe/confirm", json=body, headers=headers)


def test_the_plan_that_was_paid_is_set_on_return_without_a_webhook(
    billing_api: TestClient, db: Connection, fake: FakeStripe
) -> None:
    headers = login(db)
    user = user_of(headers)
    insert(db, "subscriptions", user_id=user, plan_id="starter", status="trialing",
           current_period_start=NOW, current_period_end=NOW + timedelta(days=14),
           trial_end=NOW + timedelta(days=14))  # fmt: skip
    paid_session(fake, user)
    for _ in range(2):  # Reloading the page changes nothing.
        assert confirm(billing_api, headers).json() == {"status": "paid", "kind": "plan"}
        state = billing_api.get("/api/billing", headers=headers).json()
        assert state["subscription"]["plan_id"] == "pro"
        assert state["subscription"]["status"] == "active"
        assert [i["amount_minor"] for i in state["invoices"]] == [4900]


def test_a_return_without_a_payment_or_by_someone_else_changes_nothing(
    billing_api: TestClient, db: Connection, fake: FakeStripe
) -> None:
    headers = login(db)
    user = user_of(headers)
    assert confirm(billing_api, headers).status_code == 404  # Stripe does not know it.
    paid_session(fake, user, status="open", payment_status="unpaid")
    assert confirm(billing_api, headers).json()["status"] == "open"
    paid_session(fake, user)
    assert confirm(billing_api, login(db)).status_code == 404
    assert db.execute("select 1 from subscriptions where user_id = %s", (user,)).fetchone() is None


def test_pkr_checkout_is_not_open_yet(billing_api: TestClient, db: Connection,
                                      fake: FakeStripe) -> None:  # fmt: skip
    body = {"plan": "starter", "period": "month", "currency": "PKR"}
    response = billing_api.post("/api/billing/checkout", json=body, headers=login(db))
    assert code(response) == (409, "pkr_not_open")
    assert fake.calls == []


def test_a_subscriber_changes_plan_instead_of_paying_twice(
    billing_api: TestClient, db: Connection, fake: FakeStripe
) -> None:
    headers = login(db)
    subscribe(db, user_of(headers))
    body = {"plan": "pro", "period": "month", "currency": "USD"}
    response = billing_api.post("/api/billing/checkout", json=body, headers=headers)
    assert code(response) == (409, "already_subscribed")


def test_without_stripe_or_its_prices_nothing_is_charged(api: TestClient, db: Connection,
                                                         settings: Settings) -> None:  # fmt: skip
    body = {"plan": "pro", "period": "month", "currency": "USD"}
    assert code(api.post("/api/billing/checkout", json=body, headers=login(db))) == (
        503, "payments_not_set_up")  # fmt: skip
    settings.stripe_secret_key = SecretStr("sk_live_x")  # Refused: live mode is off.
    assert code(api.post("/api/billing/checkout", json=body, headers=login(db)))[0] == 503


# Plan changes ------------------------------------------------------------------------------


def test_an_upgrade_is_prorated_and_charged_at_once(billing_api: TestClient, db: Connection,
                                                    fake: FakeStripe) -> None:  # fmt: skip
    headers = login(db)
    subscribe(db, user_of(headers))
    body = {"plan": "pro", "period": "month"}
    response = billing_api.post("/api/billing/change-plan", json=body, headers=headers)
    assert (response.status_code, response.json()) == (200, {"status": "pending"})
    form = fake.posts(f"/v1/subscriptions/sub_{user_of(headers).hex[:10]}")[0]
    assert form["items[0][id]"] == ["si_plan"]
    assert form["items[0][price]"] == ["price_pro_m"]
    assert form["proration_behavior"] == ["always_invoice"]
    assert form["payment_behavior"] == ["pending_if_incomplete"]
    assert scheduled(db, user_of(headers)) == ("starter", None)  # Changes on Stripe's event.
    assert form["metadata[kyro_scheduled_plan]"] == ["none"]
    # A retry (after a declined card, say) is a new request, not Stripe's cached answer; it sets
    # the same price, so Stripe charges nothing more.
    again = billing_api.post("/api/billing/change-plan", json=body, headers=headers)
    assert again.status_code == 200
    keys = [k for m, _, _, k in fake.calls if m == "POST"]
    assert len(keys) == 2 and keys[0] != keys[1]


def test_a_failed_upgrade_payment_leaves_the_plan_unchanged(
    billing_api: TestClient, db: Connection, fake: FakeStripe
) -> None:
    headers = login(db)
    subscribe(db, user_of(headers))
    fake.pending = True
    response = billing_api.post("/api/billing/change-plan", json={"plan": "agency",
                                "period": "month"}, headers=headers)  # fmt: skip
    assert code(response) == (402, "payment_declined")
    assert scheduled(db, user_of(headers)) == ("starter", None)


def test_a_downgrade_is_scheduled_without_proration_and_can_be_undone(
    billing_api: TestClient, db: Connection, fake: FakeStripe
) -> None:
    headers = login(db)
    user = user_of(headers)
    subscribe(db, user, "pro")
    fake.items = [{"id": "si_plan", "price": {"id": "price_pro_m"}}]
    body = {"plan": "starter", "period": "month", "when": "period_end"}
    response = billing_api.post("/api/billing/change-plan", json=body, headers=headers)
    assert response.json() == {"status": "scheduled"}
    form = fake.posts(f"/v1/subscriptions/sub_{user.hex[:10]}")[0]
    assert form["proration_behavior"] == ["none"]
    assert form["metadata[kyro_scheduled_plan]"] == ["starter"]  # Read by the handler (D-074).
    assert "payment_behavior" not in form
    assert scheduled(db, user) == ("pro", "starter")
    assert billing_api.delete("/api/billing/scheduled-change", headers=headers).status_code == 204
    assert fake.posts(f"/v1/subscriptions/sub_{user.hex[:10]}")[1]["items[0][price]"] == [
        "price_pro_m"
    ]
    assert scheduled(db, user) == ("pro", None)


def test_switch_now_records_the_brand_to_keep(billing_api: TestClient, db: Connection,
                                              fake: FakeStripe) -> None:  # fmt: skip
    headers = login(db)
    user = user_of(headers)
    subscribe(db, user, "agency")
    keep = insert(db, "brands", user_id=user, domain="keep.example", status="active")
    body = {"plan": "pro", "period": "month", "when": "now", "keep_brand_id": str(keep)}
    assert billing_api.post("/api/billing/change-plan", json=body, headers=headers).json() == {
        "status": "pending"
    }
    row = db.execute(
        "select keep_brand_id, scheduled_plan_id from subscriptions where user_id = %s", (user,)
    ).fetchone()
    assert row == (keep, None)


def test_someone_elses_brand_cannot_be_kept(billing_api: TestClient, db: Connection) -> None:
    headers, other = login(db), login(db)
    subscribe(db, user_of(headers), "agency")
    theirs = insert(db, "brands", user_id=user_of(other), domain="theirs.example")
    body = {"plan": "pro", "period": "month", "keep_brand_id": str(theirs)}
    response = billing_api.post("/api/billing/change-plan", json=body, headers=headers)
    assert code(response) == (404, "brand_not_found")


@pytest.mark.parametrize(
    ("current", "body", "expected"),
    [
        (("starter", "month"), {"plan": "starter", "period": "month"}, "no_change"),
        (("pro", "year"), {"plan": "pro", "period": "month"}, "period_change_at_renewal"),
        (("pro", "year"), {"plan": "starter", "period": "month"}, "period_change_at_renewal"),
    ],
)
def test_changes_that_are_not_offered(billing_api: TestClient, db: Connection,
                                      current: tuple[str, str], body: dict[str, str],
                                      expected: str) -> None:  # fmt: skip
    headers = login(db)
    subscribe(db, user_of(headers), *current)
    response = billing_api.post("/api/billing/change-plan", json=body, headers=headers)
    assert code(response) == (409, expected)


def test_no_change_while_a_payment_is_overdue(billing_api: TestClient, db: Connection) -> None:
    headers = login(db)
    subscribe(db, user_of(headers), status="past_due")
    response = billing_api.post("/api/billing/change-plan", json={"plan": "pro",
                                "period": "month"}, headers=headers)  # fmt: skip
    assert code(response) == (409, "payment_overdue")


def test_cancel_and_keep_ask_stripe_for_the_end_of_the_period(
    billing_api: TestClient, db: Connection, fake: FakeStripe
) -> None:
    headers = login(db)
    user = user_of(headers)
    subscribe(db, user)
    assert billing_api.post("/api/billing/cancel", headers=headers).status_code == 204
    assert billing_api.delete("/api/billing/cancel", headers=headers).status_code == 204
    forms = fake.posts(f"/v1/subscriptions/sub_{user.hex[:10]}")
    assert [f["cancel_at_period_end"] for f in forms] == [["true"], ["false"]]


# Add-ons and the portal --------------------------------------------------------------------


def test_a_top_up_needs_a_paid_plan(billing_api: TestClient, db: Connection,
                                    fake: FakeStripe) -> None:  # fmt: skip
    response = billing_api.post("/api/billing/topup", json={"currency": "USD"}, headers=login(db))
    assert response.status_code == 402
    assert response.json()["detail"]["required_plan"] == "starter"
    assert fake.calls == []


def test_a_top_up_is_a_one_off_checkout(billing_api: TestClient, db: Connection,
                                        fake: FakeStripe) -> None:  # fmt: skip
    headers = login(db)
    subscribe(db, user_of(headers))
    response = billing_api.post("/api/billing/topup", json={"currency": "USD"}, headers=headers)
    assert response.status_code == 200
    form = fake.posts("/v1/checkout/sessions")[0]
    assert form["mode"] == ["payment"]
    assert form["line_items[0][price]"] == ["price_credits"]
    assert form["metadata[kind]"] == ["top_up"]
    assert form["payment_intent_data[metadata][user_id]"] == [str(user_of(headers))]


def test_extra_questions_are_added_prorated_and_removed_without_a_refund(
    billing_api: TestClient, db: Connection, fake: FakeStripe
) -> None:
    headers = login(db)
    subscribe(db, user_of(headers))
    assert billing_api.post("/api/billing/addons", json={"quantity": 1},
                            headers=headers).status_code == 202  # fmt: skip
    added = fake.posts("/v1/subscription_items")[0]
    assert added["price"] == ["price_questions"]
    assert added["proration_behavior"] == ["always_invoice"]
    fake.items.append({"id": "si_q", "price": {"id": "price_questions"}})
    assert billing_api.post("/api/billing/addons", json={"quantity": 1},
                            headers=headers).status_code == 202  # fmt: skip
    assert len(fake.posts("/v1/subscription_items")) == 1  # Already there: nothing more.
    assert billing_api.post("/api/billing/addons", json={"quantity": 0},
                            headers=headers).status_code == 202  # fmt: skip
    removed = [c for c in fake.calls if c[0] == "DELETE"]
    assert removed[0][1] == "/v1/subscription_items/si_q"
    assert removed[0][2]["proration_behavior"] == ["none"]


def test_the_portal_needs_a_customer(billing_api: TestClient, db: Connection) -> None:
    headers = login(db)
    assert code(billing_api.post("/api/billing/portal", headers=headers)) == (409, "no_customer")
    insert(db, "billing_customers", user_id=user_of(headers), provider="stripe",
           customer_id="cus_x")  # fmt: skip
    response = billing_api.post("/api/billing/portal", headers=headers)
    assert response.json()["url"] == "https://billing.stripe.com/p/s"


def test_a_declined_card_is_reported_and_nothing_changes(
    billing_api: TestClient, db: Connection, fake: FakeStripe
) -> None:
    headers = login(db)
    subscribe(db, user_of(headers))
    fake.decline = True
    response = billing_api.post("/api/billing/change-plan", json={"plan": "pro",
                                "period": "month"}, headers=headers)  # fmt: skip
    assert code(response) == (402, "payment_declined")


def test_the_billing_state_lists_invoices_from_stored_rows(
    billing_api: TestClient, db: Connection
) -> None:
    headers = login(db)
    user = user_of(headers)
    subscribe(db, user)
    number = f"in_{uuid4().hex[:10]}"
    insert(db, "invoices", user_id=user, provider="stripe", provider_invoice_id=number,
           livemode=False, currency="USD", amount_minor=1900, status="paid", issued_at=NOW,
           number="K-1", pdf_url="https://pay.stripe.com/x")  # fmt: skip
    state = billing_api.get("/api/billing", headers=headers).json()
    assert state["subscription"]["plan_id"] == "starter"
    assert state["invoices"][0]["number"] == "K-1"
    assert state["invoices"][0]["amount_minor"] == 1900
    assert state["usd_open"] is True and state["pkr_open"] is False


def test_an_upgrade_over_a_scheduled_downgrade_first_restores_the_paid_price(
    billing_api: TestClient, db: Connection, fake: FakeStripe
) -> None:
    headers = login(db)
    user = user_of(headers)
    subscribe(db, user, "pro")
    db.execute("update subscriptions set scheduled_plan_id = 'starter' where user_id = %s", (user,))
    fake.items = [{"id": "si_plan", "price": {"id": "price_starter_m"}}]  # The scheduled price.
    body = {"plan": "agency", "period": "month"}
    assert billing_api.post("/api/billing/change-plan", json=body, headers=headers).json() == {
        "status": "pending"
    }
    restore, upgrade = fake.posts(f"/v1/subscriptions/sub_{user.hex[:10]}")
    # Pro, the price paid, goes back with no proration; then Stripe credits Pro, not Starter.
    assert restore["items[0][price]"] == ["price_pro_m"]
    assert restore["proration_behavior"] == ["none"]
    assert upgrade["items[0][price]"] == ["price_agency_m"]
    assert upgrade["proration_behavior"] == ["always_invoice"]
    assert scheduled(db, user) == ("pro", None)


def test_an_unknown_outcome_keeps_the_scheduled_downgrade(
    billing_api: TestClient, db: Connection, fake: FakeStripe, settings: Settings
) -> None:
    headers = login(db)
    user = user_of(headers)
    subscribe(db, user, "pro")
    fake.items = [{"id": "si_plan", "price": {"id": "price_pro_m"}}]
    real = fake.__call__

    def timeout(request: httpx2.Request) -> httpx2.Response:
        if request.method == "POST":
            raise httpx2.ReadTimeout("slow", request=request)
        return real(request)

    slow = StripeClient(settings, transport=httpx2.MockTransport(timeout))
    billing_api.app.dependency_overrides[routes.get_stripe] = lambda: slow  # type: ignore[attr-defined]
    body = {"plan": "starter", "period": "month", "when": "period_end"}
    response = billing_api.post("/api/billing/change-plan", json=body, headers=headers)
    assert response.status_code == 502
    # Stripe may have applied it: the record stays, so its event is read as scheduled.
    assert scheduled(db, user) == ("pro", "starter")


def test_a_refused_change_leaves_nothing_recorded(
    billing_api: TestClient, db: Connection, fake: FakeStripe
) -> None:
    headers = login(db)
    user = user_of(headers)
    subscribe(db, user, "pro")
    fake.items = [{"id": "si_plan", "price": {"id": "price_pro_m"}}]
    fake.decline = True
    body = {"plan": "starter", "period": "month", "when": "period_end"}
    assert (
        billing_api.post("/api/billing/change-plan", json=body, headers=headers).status_code == 402
    )
    assert scheduled(db, user) == ("pro", None)


def test_a_declined_upgrade_puts_the_scheduled_downgrade_back(
    billing_api: TestClient, db: Connection, fake: FakeStripe
) -> None:
    headers = login(db)
    user = user_of(headers)
    subscribe(db, user, "pro")
    db.execute("update subscriptions set scheduled_plan_id = 'starter' where user_id = %s", (user,))
    fake.items = [{"id": "si_plan", "price": {"id": "price_starter_m"}}]
    fake.pending = True
    body = {"plan": "agency", "period": "month"}
    response = billing_api.post("/api/billing/change-plan", json=body, headers=headers)
    assert code(response) == (402, "payment_declined")
    restore, upgrade, again = fake.posts(f"/v1/subscriptions/sub_{user.hex[:10]}")
    assert restore["items[0][price]"] == ["price_pro_m"]
    assert upgrade["items[0][price]"] == ["price_agency_m"]
    # The lower price and its marker go back, so renewal bills Starter as scheduled.
    assert again["items[0][price]"] == ["price_starter_m"]
    assert again["proration_behavior"] == ["none"]
    assert again["metadata[kyro_scheduled_plan]"] == ["starter"]
    assert scheduled(db, user) == ("pro", "starter")


def test_a_second_upgrade_click_restores_nothing(
    billing_api: TestClient, db: Connection, fake: FakeStripe
) -> None:
    headers = login(db)
    user = user_of(headers)
    subscribe(db, user, "pro")
    # The first click already upgraded on Stripe; its event has not arrived yet.
    db.execute("update subscriptions set scheduled_plan_id = 'starter' where user_id = %s", (user,))
    fake.items = [{"id": "si_plan", "price": {"id": "price_agency_m"}}]
    body = {"plan": "agency", "period": "month"}
    assert (
        billing_api.post("/api/billing/change-plan", json=body, headers=headers).status_code == 200
    )
    (only,) = fake.posts(f"/v1/subscriptions/sub_{user.hex[:10]}")
    assert only["items[0][price]"] == ["price_agency_m"]  # Same price: Stripe charges nothing more.


def test_extra_questions_added_back_in_a_paid_period_are_not_charged_again(
    billing_api: TestClient, db: Connection, fake: FakeStripe
) -> None:
    headers = login(db)
    user = user_of(headers)
    subscribe(db, user)
    insert(db, "subscription_add_ons", user_id=user, add_on_id="questions_25", status="active",
           provider_item_id=f"si_old_{uuid4().hex[:6]}",
           current_period_end=NOW + timedelta(days=20))  # fmt: skip
    assert billing_api.post("/api/billing/addons", json={"quantity": 1},
                            headers=headers).status_code == 202  # fmt: skip
    added = fake.posts("/v1/subscription_items")[0]
    assert added["proration_behavior"] == ["none"]
    assert "payment_behavior" not in added
