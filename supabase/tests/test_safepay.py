"""Safepay (PKR), off by default (FR-10.5, D-075, D-109). Contract tests on the shapes that the real
sandbox answered with on 23 December 2026: nothing here reaches Safepay."""

import hashlib
import hmac
import json
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import parse_qs, urlsplit
from uuid import UUID, uuid4

import httpx2
import psycopg
import pytest
from fastapi.testclient import TestClient
from kyro_api import entitlements
from kyro_api.billing import pkr, webhooks
from kyro_api.billing import safepay as safepay_api
from kyro_api.billing.events import HandlerFailedError, Incoming, receive
from kyro_api.billing.stripe import BillingNotReadyError, SignatureError
from kyro_api.settings import Settings
from pydantic import SecretStr
from seed import create_user
from test_billing_api import user_of
from test_brands_api import code, login

Connection = psycopg.Connection[Any]
START = datetime(2026, 12, 1, tzinfo=UTC)
DAY = timedelta(days=1)
SECRET = "whsec_safepay_test"  # noqa: S105 - not a real secret


# PKR proration, by hand (D-075) ------------------------------------------------------------


@pytest.mark.parametrize(
    ("old", "new", "now", "expected"),
    [
        # Starter to Pro, 10 of 31 days left: 600,000 x 10/31 = 193,548.39 paisa, rounded up to
        # the next whole rupee: Rs 1,936.
        (399900, 999900, START + 21 * DAY, 193600),
        # Pro to Agency, half of the period left: 1,100,000 / 2 = 550,000 exactly: Rs 5,500.
        (999900, 2099900, START + timedelta(days=15, hours=12), 550000),
        # After an early renewal, 41 days are paid: 600,000 x 41/31 = 793,548.39: Rs 7,936.
        (399900, 999900, START - 10 * DAY, 793600),
        # One second left: 600,000 / 2,678,400 = 0.22 paisa, never rounded down to nothing.
        (399900, 999900, START + 31 * DAY - timedelta(seconds=1), 100),
        # Nothing left, or a lower plan: no charge.
        (399900, 999900, START + 31 * DAY, 0),
        (999900, 399900, START + DAY, 0),
    ],
)
def test_upgrade_charge(old: int, new: int, now: datetime, expected: int) -> None:
    assert pkr.upgrade_charge(old, new, 31 * DAY, START + 31 * DAY, now) == expected


# Adapter contract -------------------------------------------------------------------------


def configured(**changes: Any) -> Settings:
    values: dict[str, Any] = {
        "safepay_enabled": True, "safepay_api_key": SecretStr("sec_test"),
        "safepay_secret_key": SecretStr("secret_test"),
        "safepay_webhook_secret": SecretStr(SECRET),
    } | changes  # fmt: skip
    return Settings(_env_file=None, **values)


@pytest.mark.parametrize(
    ("changes", "code"),
    [
        ({"safepay_enabled": False}, "safepay_off"),
        ({"billing_live_mode": True}, "safepay_live_unverified"),
        ({"safepay_secret_key": SecretStr("")}, "safepay_not_configured"),
    ],
)
def test_the_adapter_stays_off_unless_configured_for_the_sandbox(changes: dict[str, Any],
                                                                 code: str) -> None:  # fmt: skip
    with pytest.raises(BillingNotReadyError) as raised:
        safepay_api.SafepayClient(configured(**changes))
    assert raised.value.code == code


def sign(body: bytes, secret: str = SECRET) -> str:
    return hmac.new(secret.encode(), body, hashlib.sha512).hexdigest()


def event(tracker: str, kind: str = "payment.succeeded", token: str | None = None) -> bytes:
    data = {"tracker": tracker, "state": "TRACKER_ENDED"}
    return json.dumps({"token": token or f"evt_{uuid4().hex}", "type": kind, "data": data}).encode()


def test_the_signature_covers_the_raw_body() -> None:
    body = event("track_1")
    safepay_api.verify_signature(body, sign(body), SECRET)
    for header in (None, "", "zz" * 64, sign(body, "other"), sign(body + b" ")):
        with pytest.raises(SignatureError):
            safepay_api.verify_signature(body, header, SECRET)
    # A re-serialised body (the docs sample) does not match the raw one: Kyro checks the raw one.
    spaced = json.dumps(json.loads(body), indent=2).encode()
    with pytest.raises(SignatureError):
        safepay_api.verify_signature(body, sign(spaced), SECRET)


@pytest.mark.parametrize(
    "body",
    [
        b"[]",
        b'{"token": "evt_1", "type": "payment.succeeded", "data": {}}',
        b'{"token": "x_1", "type": "payment.succeeded", "data": {"tracker": "track_1"}}',
        b'{"token": "evt_1", "type": "payment.succeeded", "data": {"tracker": "track_1/../x"}}',
    ],
)
def test_strange_events_are_refused(body: bytes) -> None:
    with pytest.raises(ValueError):
        safepay_api.parse_event(body)


def test_the_tracker_may_be_an_object() -> None:
    body = json.dumps({"token": "evt_9", "type": "payment.succeeded",
                       "data": {"tracker": {"token": "track_9"}}}).encode()  # fmt: skip
    assert safepay_api.parse_event(body).tracker == "track_9"


class FakeSafepay:
    """Answers in the shapes the real sandbox used (D-109); records requests."""

    def __init__(self) -> None:
        self.states: dict[str, tuple[str, int]] = {}
        self.requests: list[httpx2.Request] = []

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        assert request.headers["x-sfpy-merchant-secret"] == "secret_test"
        if request.url.path == "/order/payments/v3/":
            body = json.loads(request.content)
            assert body["merchant_api_key"] == "sec_test"
            tracker = f"track_{uuid4().hex[:12]}"
            self.states[tracker] = ("TRACKER_STARTED", body["amount"])
            return httpx2.Response(200, json={"data": {"tracker": {"token": tracker}}})
        if request.url.path == "/client/passport/v1/token":
            return httpx2.Response(200, json={"data": "tbt token/1"})
        tracker = request.url.path.rsplit("/", 1)[-1]
        if tracker not in self.states:
            return httpx2.Response(404, json={"error": "unknown"})
        state, amount = self.states[tracker]
        total = {"currency": "PKR", "amount": amount}
        return httpx2.Response(200, json={"ok": True, "data": {
            "token": tracker, "state": state,
            "purchase_totals": {"quote_amount": total, "base_amount": total}}})  # fmt: skip

    def pay(self, tracker: str, state: str = "TRACKER_ENDED", amount: int | None = None) -> None:
        self.states[tracker] = (state, self.states[tracker][1] if amount is None else amount)


@pytest.fixture
def fake() -> FakeSafepay:
    return FakeSafepay()


@pytest.fixture
def client(fake: FakeSafepay) -> safepay_api.SafepayClient:
    return safepay_api.SafepayClient(configured(), transport=httpx2.MockTransport(fake))


def deliver(db: Connection, client: safepay_api.SafepayClient, tracker: str,
            token: str | None = None, kind: str = "payment.updated") -> str:  # fmt: skip
    incoming = Incoming("safepay", token or f"evt_{uuid4().hex}", kind, False,
                        {"tracker": tracker})  # fmt: skip
    return receive(db, incoming, pkr.handler(client))


def current(db: Connection, user: UUID) -> tuple[Any, ...]:
    row = db.execute(
        "select plan_id, period, status, current_period_start, current_period_end "
        "from subscriptions where user_id = %s and status <> 'ended'",
        (user,),
    ).fetchone()
    assert row is not None
    return tuple(row)


# Orders -----------------------------------------------------------------------------------


def test_a_paid_first_month_starts_the_plan_once(
    db: Connection, fake: FakeSafepay, client: safepay_api.SafepayClient
) -> None:
    user = create_user(db)
    tracker = pkr.create_order(db, client, user, plan="starter", period="month")
    assert json.loads(fake.requests[0].content)["amount"] == 399900  # From `prices`: Rs 3,999.
    assert deliver(db, client, tracker) == "ignored"  # Not paid yet: nothing changes.
    assert entitlements.load(db, user).plan.id == "free"
    fake.pay(tracker)
    same = f"evt_{uuid4().hex}"
    assert deliver(db, client, tracker, same) == "processed"
    assert deliver(db, client, tracker, same) == "duplicate"
    assert deliver(db, client, tracker) == "ignored"  # Another event: already applied.
    assert current(db, user)[:3] == ("starter", "month", "active")
    assert db.execute(
        "select amount_minor, status from invoices where provider_invoice_id = %s", (tracker,)
    ).fetchone() == (399900, "paid")


def test_a_renewal_paid_early_adds_a_period_to_the_paid_end(
    db: Connection, fake: FakeSafepay, client: safepay_api.SafepayClient
) -> None:
    user = create_user(db)
    first = pkr.create_order(db, client, user, plan="pro", period="month")
    fake.pay(first)
    pkr.apply(db, client, first, now=START)
    second = pkr.create_order(db, client, user, plan="pro", period="month", now=START + 25 * DAY)
    fake.pay(second)
    pkr.apply(db, client, second, now=START + 25 * DAY)
    _, _, _, begins, ends = current(db, user)
    # The start stays, so the monthly cycle (credits, monthly limits) keeps its dates.
    assert begins == START
    assert ends == datetime(2027, 2, 1, tzinfo=UTC)
    assert entitlements.load(db, user, now=START + 26 * DAY).cycle.start == START


def test_an_upgrade_charges_the_prorated_difference_and_keeps_the_date(
    db: Connection, fake: FakeSafepay, client: safepay_api.SafepayClient
) -> None:
    user = create_user(db)
    first = pkr.create_order(db, client, user, plan="starter", period="month", now=START)
    fake.pay(first)
    pkr.apply(db, client, first, now=START)
    upgrade = pkr.create_order(db, client, user, plan="pro", period="month", now=START + 21 * DAY)
    assert json.loads(fake.requests[-1].content)["amount"] == 193600  # The hand calculation.
    fake.pay(upgrade)
    pkr.apply(db, client, upgrade, now=START + 21 * DAY)
    plan, _, _, begins, ends = current(db, user)
    assert (plan, begins, ends) == ("pro", START, datetime(2027, 1, 1, tzinfo=UTC))


@pytest.mark.parametrize(("plan", "period"), [("starter", "month"), ("starter", "year")])
def test_downgrades_wait_for_the_end_of_the_period(
    db: Connection, fake: FakeSafepay, client: safepay_api.SafepayClient, plan: str, period: str
) -> None:
    user = create_user(db)
    first = pkr.create_order(db, client, user, plan="pro", period="month", now=START)
    fake.pay(first)
    pkr.apply(db, client, first, now=START)
    with pytest.raises(ValueError, match="change_at_renewal"):
        pkr.create_order(db, client, user, plan=plan, period=period, now=START + DAY)


def test_a_paid_amount_that_differs_from_the_order_is_never_applied(
    db: Connection, fake: FakeSafepay, client: safepay_api.SafepayClient
) -> None:
    user = create_user(db)
    tracker = pkr.create_order(db, client, user, plan="starter", period="month")
    fake.pay(tracker, amount=100)
    with pytest.raises(HandlerFailedError):  # Stored as failed; Safepay delivers it again.
        deliver(db, client, tracker)
    assert entitlements.load(db, user).plan.id == "free"


def test_a_top_up_grants_10_credits_once_and_a_refund_takes_them_back(
    db: Connection, fake: FakeSafepay, client: safepay_api.SafepayClient
) -> None:
    user = paid_plan(db, fake, client, "starter")  # Top-ups start on a paid plan.
    tracker = pkr.create_order(db, client, user, plan=None, period="once")
    assert json.loads(fake.requests[-1].content)["amount"] == 140000  # Rs 1,400.
    fake.pay(tracker)
    deliver(db, client, tracker)
    deliver(db, client, tracker)
    left = db.execute("select private.available_credits(%s)", (user,)).fetchone()
    assert left == (10,)
    fake.pay(tracker, "TRACKER_REFUNDED")
    assert deliver(db, client, tracker) == "processed"
    assert db.execute("select private.available_credits(%s)", (user,)).fetchone() == (0,)
    assert db.execute(
        "select status from invoices where provider_invoice_id = %s", (tracker,)
    ).fetchone() == ("refunded",)


def test_a_cancelled_payment_closes_the_order(
    db: Connection, fake: FakeSafepay, client: safepay_api.SafepayClient
) -> None:
    user = create_user(db)
    tracker = pkr.create_order(db, client, user, plan="starter", period="month")
    fake.pay(tracker, "TRACKER_CANCELLED")
    assert deliver(db, client, tracker) == "processed"
    fake.pay(tracker)  # Paid after it was closed: never applied (the team refunds it).
    assert deliver(db, client, tracker) == "ignored"
    assert entitlements.load(db, user).plan.id == "free"


# Webhook ----------------------------------------------------------------------------------


def test_the_webhook_is_off_until_enabled(api: TestClient) -> None:
    body = event("track_1")
    response = api.post("/api/webhooks/safepay", content=body,
                        headers={"x-sfpy-signature": sign(body)})  # fmt: skip
    assert response.status_code == 404


def test_the_webhook_checks_the_signature_then_reads_safepay(
    api: TestClient, db: Connection, fake: FakeSafepay, client: safepay_api.SafepayClient,
    database_url: str,
) -> None:  # fmt: skip
    def connect() -> Iterator[Connection]:
        with psycopg.connect(database_url, autocommit=True) as connection:
            yield connection

    api.app.dependency_overrides[webhooks.connector] = lambda: connect  # type: ignore[attr-defined]
    api.app.dependency_overrides[webhooks.get_safepay] = lambda: client  # type: ignore[attr-defined]
    api.app.dependency_overrides[webhooks.get_settings] = lambda: configured()  # type: ignore[attr-defined]
    user = create_user(db)
    tracker = pkr.create_order(db, client, user, plan="starter", period="month")
    body = event(tracker)
    bad = api.post("/api/webhooks/safepay", content=body, headers={"x-sfpy-signature": "0" * 128})
    assert bad.status_code == 400
    fake.pay(tracker)
    good = api.post("/api/webhooks/safepay", content=body,
                    headers={"x-sfpy-signature": sign(body)})  # fmt: skip
    assert good.json() == {"received": True, "outcome": "processed"}
    again = api.post("/api/webhooks/safepay", content=body,
                     headers={"x-sfpy-signature": sign(body)})  # fmt: skip
    assert again.json()["outcome"] == "duplicate"
    assert entitlements.load(db, user).plan.id == "starter"


def paid_plan(db: Connection, fake: FakeSafepay, client: safepay_api.SafepayClient, plan: str,
              now: datetime = START) -> UUID:  # fmt: skip
    user = create_user(db)
    tracker = pkr.create_order(db, client, user, plan=plan, period="month", now=now)
    fake.pay(tracker)
    pkr.apply(db, client, tracker, now=now)
    return user


def order_status(db: Connection, tracker: str) -> str:
    row = db.execute("select status from payment_orders where tracker = %s", (tracker,)).fetchone()
    assert row is not None
    return str(row[0])


def test_an_upgrade_paid_after_its_period_ended_buys_nothing(
    db: Connection, fake: FakeSafepay, client: safepay_api.SafepayClient
) -> None:
    user = paid_plan(db, fake, client, "starter")
    upgrade = pkr.create_order(db, client, user, plan="pro", period="month", now=START + 30 * DAY)
    assert json.loads(fake.requests[-1].content)["amount"] == 19400  # One day: Rs 194.
    fake.pay(upgrade)
    pkr.apply(db, client, upgrade, now=START + 32 * DAY)
    assert order_status(db, upgrade) == "stale"  # Paid, but bought nothing: the team refunds.
    assert db.execute(
        "select plan_id from subscriptions where user_id = %s", (user,)
    ).fetchone() == ("starter",)


def test_an_upgrade_priced_before_a_renewal_buys_nothing(
    db: Connection, fake: FakeSafepay, client: safepay_api.SafepayClient
) -> None:
    user = paid_plan(db, fake, client, "starter")
    upgrade = pkr.create_order(db, client, user, plan="pro", period="month", now=START + 30 * DAY)
    renew = pkr.create_order(db, client, user, plan="starter", period="month", now=START + 30 * DAY)
    fake.pay(renew)
    pkr.apply(db, client, renew, now=START + 30 * DAY)
    fake.pay(upgrade)
    pkr.apply(db, client, upgrade, now=START + 30 * DAY)
    assert order_status(db, upgrade) == "stale"
    assert current(db, user)[0] == "starter"


def test_a_refunded_upgrade_puts_the_old_plan_back(
    db: Connection, fake: FakeSafepay, client: safepay_api.SafepayClient
) -> None:
    user = paid_plan(db, fake, client, "starter")
    upgrade = pkr.create_order(db, client, user, plan="pro", period="month", now=START + DAY)
    fake.pay(upgrade)
    pkr.apply(db, client, upgrade, now=START + DAY)
    fake.pay(upgrade, "TRACKER_REFUNDED")
    pkr.apply(db, client, upgrade, now=START + 2 * DAY)
    plan, _, status, _, ends = current(db, user)
    assert (plan, status, ends) == ("starter", "active", START + 31 * DAY)  # The month stays.


def test_a_refunded_renewal_takes_back_only_its_month(
    db: Connection, fake: FakeSafepay, client: safepay_api.SafepayClient
) -> None:
    user = paid_plan(db, fake, client, "starter")
    renew = pkr.create_order(db, client, user, plan="starter", period="month", now=START + 20 * DAY)
    fake.pay(renew)
    pkr.apply(db, client, renew, now=START + 20 * DAY)
    fake.pay(renew, "TRACKER_DISPUTED")
    pkr.apply(db, client, renew, now=START + 21 * DAY)
    assert current(db, user)[4] == START + 31 * DAY


def test_a_refunded_first_month_ends_the_plan(
    db: Connection, fake: FakeSafepay, client: safepay_api.SafepayClient
) -> None:
    user = create_user(db)
    tracker = pkr.create_order(db, client, user, plan="starter", period="month", now=START)
    fake.pay(tracker)
    pkr.apply(db, client, tracker, now=START)
    fake.pay(tracker, "TRACKER_REFUNDED")
    pkr.apply(db, client, tracker, now=START + DAY)
    assert entitlements.load(db, user, now=START + DAY).plan.id == "free"


def test_a_partial_refund_changes_nothing(
    db: Connection, fake: FakeSafepay, client: safepay_api.SafepayClient
) -> None:
    user = paid_plan(db, fake, client, "starter")
    tracker = db.execute(
        "select tracker from payment_orders where user_id = %s", (user,)
    ).fetchone()
    assert tracker is not None
    fake.pay(tracker[0], "TRACKER_PARTIAL_REFUND")
    assert pkr.apply(db, client, tracker[0], now=START + DAY) is False
    assert order_status(db, tracker[0]) == "paid"
    assert current(db, user)[0] == "starter"


def test_a_success_event_while_safepay_still_reports_open_is_retried(
    db: Connection, client: safepay_api.SafepayClient
) -> None:
    user = create_user(db)
    tracker = pkr.create_order(db, client, user, plan="starter", period="month")
    with pytest.raises(HandlerFailedError):
        deliver(db, client, tracker, kind="payment.succeeded")


def test_top_ups_and_pkr_plans_need_the_right_account(
    db: Connection, client: safepay_api.SafepayClient
) -> None:
    user = create_user(db)
    with pytest.raises(ValueError, match="plan_required"):
        pkr.create_order(db, client, user, plan=None, period="once")
    usd = create_user(db)
    db.execute(
        "insert into subscriptions (user_id, plan_id, provider, provider_subscription_id, "
        "currency, period, status, current_period_start, current_period_end) values "
        "(%s, 'starter', 'stripe', %s, 'USD', 'month', 'active', now(), "
        "now() + interval '30 days')",
        (usd, f"sub_{uuid4().hex[:10]}"),
    )
    with pytest.raises(ValueError, match="already_subscribed"):
        pkr.create_order(db, client, usd, plan="pro", period="month")


def test_a_renewal_paid_after_the_plan_changed_cuts_no_paid_time(
    db: Connection, fake: FakeSafepay, client: safepay_api.SafepayClient
) -> None:
    user = paid_plan(db, fake, client, "starter")
    renew = pkr.create_order(db, client, user, plan="starter", period="month", now=START + DAY)
    upgrade = pkr.create_order(db, client, user, plan="pro", period="month", now=START + DAY)
    fake.pay(upgrade)
    pkr.apply(db, client, upgrade, now=START + DAY)
    fake.pay(renew)
    pkr.apply(db, client, renew, now=START + 2 * DAY)
    assert order_status(db, renew) == "stale"
    assert current(db, user)[0] == "pro" and current(db, user)[4] == START + 31 * DAY


# The checkout and the return from Safepay's page (D-109) ------------------------------------


@pytest.fixture
def pkr_api(api: TestClient, client: safepay_api.SafepayClient) -> TestClient:
    api.app.dependency_overrides[webhooks.get_safepay] = lambda: client  # type: ignore[attr-defined]
    return api


STARTER = {"plan": "starter", "period": "month", "currency": "PKR"}


def checkout(api: TestClient, headers: dict[str, str]) -> dict[str, list[str]]:
    response = api.post("/api/billing/checkout", json=STARTER, headers=headers)
    assert response.status_code == 200, response.text
    url = urlsplit(response.json()["url"])
    assert (url.scheme, url.netloc, url.path) == (
        "https",
        "sandbox.api.getsafepay.com",
        "/embedded/",
    )
    return parse_qs(url.query)


def test_a_pkr_checkout_is_paid_on_safepays_page_and_confirmed_on_return(
    pkr_api: TestClient, db: Connection, fake: FakeSafepay
) -> None:
    headers = login(db)
    query = checkout(pkr_api, headers)
    tracker = query["tracker"][0]
    assert query["tbt"] == ["tbt token/1"]
    assert query["redirect_url"][0].endswith("/settings/safepay")  # No query: Safepay adds one.
    assert fake.states[tracker] == ("TRACKER_STARTED", 399900)  # The amount of the prices table.

    def confirm() -> Any:
        return pkr_api.post("/api/billing/safepay/confirm", json={"tracker": tracker},
                            headers=headers)  # fmt: skip

    assert confirm().json() == {"status": "open"}  # Coming back without paying buys nothing.
    fake.pay(tracker)
    assert confirm().json() == {"status": "paid"}
    first = current(db, user_of(headers))
    assert first[:3] == ("starter", "month", "active")
    assert confirm().json() == {"status": "paid"}  # Reloading the page adds no second period.
    assert current(db, user_of(headers)) == first
    assert pkr_api.get("/api/billing", headers=headers).json()["pkr_open"] is True


def test_a_payment_can_be_confirmed_only_by_its_owner(
    pkr_api: TestClient, db: Connection, fake: FakeSafepay
) -> None:
    tracker = checkout(pkr_api, login(db))["tracker"][0]
    fake.pay(tracker)
    other = pkr_api.post("/api/billing/safepay/confirm", json={"tracker": tracker},
                         headers=login(db))  # fmt: skip
    assert other.status_code == 404
    assert order_status(db, tracker) == "open"


def test_a_wrong_amount_is_not_confirmed(
    pkr_api: TestClient, db: Connection, fake: FakeSafepay
) -> None:
    headers = login(db)
    tracker = checkout(pkr_api, headers)["tracker"][0]
    fake.pay(tracker, amount=3999)
    answer = pkr_api.post("/api/billing/safepay/confirm", json={"tracker": tracker},
                          headers=headers)  # fmt: skip
    assert code(answer) == (502, "safepay_unconfirmed")
    assert order_status(db, tracker) == "open"
