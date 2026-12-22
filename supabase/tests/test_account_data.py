"""Export my data and Delete account (API-40, FR-10.19, BR-17, D-078)."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import httpx2
import jwt
import psycopg
import pytest
from fastapi.testclient import TestClient
from kyro_api.billing import routes
from kyro_api.billing.stripe import StripeClient
from kyro_api.settings import Settings
from pydantic import SecretStr
from seed import insert
from test_brands_api import code, login

Connection = psycopg.Connection[Any]
NOW = datetime.now(UTC)


def user_of(headers: dict[str, str]) -> UUID:
    claims = jwt.decode(headers["Authorization"][7:], options={"verify_signature": False})
    return UUID(claims["sub"])


def brand(db: Connection, user: UUID) -> tuple[UUID, str]:
    domain = f"d{uuid4().hex[:8]}.example"
    return insert(db, "brands", user_id=user, domain=domain, name="Shop", status="active"), domain


def test_the_export_holds_the_accounts_rows_and_nothing_else(
    api: TestClient, db: Connection
) -> None:
    headers, other = login(db), login(db)
    user = user_of(headers)
    mine, _ = brand(db, user)
    theirs, _ = brand(db, user_of(other))
    insert(db, "prompts", brand_id=mine, text="best clinic", normalized_text="best clinic",
           is_branded=False, source="user", status="active", activated_at=NOW)  # fmt: skip
    insert(db, "prompts", brand_id=theirs, text="their question", normalized_text="their question",
           is_branded=False, source="user", status="active", activated_at=NOW)  # fmt: skip
    response = api.get("/api/account/export", headers=headers)
    assert response.status_code == 200
    assert "attachment" in response.headers["content-disposition"]
    body = response.json()
    tables = body["tables"]
    assert [row["id"] for row in tables["brands"]] == [str(mine)]
    assert [row["text"] for row in tables["prompts"]] == ["best clinic"]
    assert tables["profiles"][0]["id"] == str(user)
    assert "their question" not in response.text
    assert "google_tokens" not in tables and "oauth_states" not in tables
    assert all("embedding" not in column for row in tables["passages"] for column in row)


class FakeStripe:
    """Subscriptions by customer. `refuse` answers every call with that HTTP status."""

    def __init__(self) -> None:
        self.subscriptions: dict[str, dict[str, str]] = {}
        self.calls: list[tuple[str, str]] = []
        self.refuse: int | None = None
        self.refuse_delete_only = False
        self.cancelled_elsewhere = False  # Cancelled meanwhile: Stripe refuses the second cancel.

    def add(self, customer: str, status: str = "active") -> str:
        sub = f"sub_{uuid4().hex[:10]}"
        self.subscriptions[sub] = {"id": sub, "customer": customer, "status": status}
        return sub

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.calls.append((request.method, request.url.path))
        if self.refuse and (request.method == "DELETE" or not self.refuse_delete_only):
            return httpx2.Response(self.refuse, json={"error": {"type": "invalid_request_error"}})
        if request.url.path == "/v1/subscriptions":
            customer = request.url.params["customer"]
            data = [s for s in self.subscriptions.values() if s["customer"] == customer]
            return httpx2.Response(200, json={"data": data, "has_more": False, "livemode": False})
        sub = request.url.path.rsplit("/", 1)[1]
        if sub not in self.subscriptions:
            return httpx2.Response(404, json={"error": {"code": "resource_missing"}})
        if request.method == "DELETE":
            self.subscriptions[sub]["status"] = "canceled"
            if self.cancelled_elsewhere:
                return httpx2.Response(400, json={"error": {"type": "invalid_request_error"}})
        return httpx2.Response(200, json={**self.subscriptions[sub], "livemode": False})


@pytest.fixture
def stripe(api: TestClient, settings: Settings) -> FakeStripe:
    fake = FakeStripe()
    settings.stripe_secret_key = SecretStr("sk_test_fake")
    client = StripeClient(settings, transport=httpx2.MockTransport(fake))
    api.app.dependency_overrides[routes.get_stripe] = lambda: client  # type: ignore[attr-defined]
    return fake


def customer(db: Connection, user: UUID) -> str:
    cus = f"cus_{uuid4().hex[:10]}"
    insert(db, "billing_customers", user_id=user, provider="stripe", customer_id=cus,
           livemode=False)  # fmt: skip
    return cus


def test_delete_needs_the_domain_typed(api: TestClient, db: Connection) -> None:
    headers = login(db)
    brand(db, user_of(headers))
    response = api.post("/api/account/delete", json={"confirm": "wrong.example"}, headers=headers)
    assert code(response) == (400, "confirm_mismatch")
    assert db.execute("select 1 from profiles where id = %s", (user_of(headers),)).fetchone()


def test_delete_removes_every_row_and_keeps_invoices_without_the_user(
    api: TestClient, db: Connection, stripe: FakeStripe
) -> None:
    headers = login(db)
    user = user_of(headers)
    shop, domain = brand(db, user)
    insert(db, "prompts", brand_id=shop, text="q", normalized_text="q", is_branded=False,
           source="user", status="active", activated_at=NOW)  # fmt: skip
    cus = customer(db, user)
    sub = stripe.add(cus, "past_due")
    missed = stripe.add(cus, "trialing")  # Its webhook has not arrived: no row in Kyro.
    stripe.add(cus, "canceled")
    insert(db, "subscriptions", user_id=user, plan_id="starter", provider="stripe",
           provider_subscription_id=sub, currency="USD", period="month", status="past_due",
           past_due_since=NOW, current_period_start=NOW - timedelta(days=3),
           current_period_end=NOW + timedelta(days=27))  # fmt: skip
    invoice = f"in_{uuid4().hex[:10]}"
    insert(db, "invoices", user_id=user, provider="stripe", provider_invoice_id=invoice,
           livemode=False, currency="USD", amount_minor=1900, status="paid",
           issued_at=NOW)  # fmt: skip
    response = api.post("/api/account/delete", json={"confirm": domain.upper()}, headers=headers)
    assert response.status_code == 204
    # Stripe stops billing first, for both running subscriptions.
    assert {stripe.subscriptions[s]["status"] for s in (sub, missed)} == {"canceled"}
    deleted = sorted(path for method, path in stripe.calls if method == "DELETE")
    assert deleted == sorted([f"/v1/subscriptions/{sub}", f"/v1/subscriptions/{missed}"])
    assert db.execute("select 1 from auth.users where id = %s", (user,)).fetchone() is None
    assert db.execute("select 1 from brands where id = %s", (shop,)).fetchone() is None
    assert db.execute("select 1 from prompts where brand_id = %s", (shop,)).fetchone() is None
    assert db.execute("select 1 from subscriptions where provider_subscription_id = %s",
                      (sub,)).fetchone() is None  # fmt: skip
    assert db.execute("select user_id from invoices where provider_invoice_id = %s",
                      (invoice,)).fetchone() == (None,)  # fmt: skip


@pytest.mark.parametrize("delete_only", [True, False])
def test_a_refused_key_deletes_nothing_while_stripe_still_bills(
    api: TestClient, db: Connection, stripe: FakeStripe, delete_only: bool
) -> None:
    headers = login(db)
    user = user_of(headers)
    _, domain = brand(db, user)
    sub = stripe.add(customer(db, user))
    stripe.refuse, stripe.refuse_delete_only = 401, delete_only  # A revoked or restricted key.
    response = api.post("/api/account/delete", json={"confirm": domain}, headers=headers)
    assert response.status_code == 502
    assert stripe.subscriptions[sub]["status"] == "active"
    assert db.execute("select 1 from auth.users where id = %s", (user,)).fetchone()


def test_a_refusal_for_a_subscription_already_cancelled_still_deletes(
    api: TestClient, db: Connection, stripe: FakeStripe
) -> None:
    headers = login(db)
    user = user_of(headers)
    _, domain = brand(db, user)
    sub = stripe.add(customer(db, user))
    stripe.cancelled_elsewhere = True
    response = api.post("/api/account/delete", json={"confirm": domain}, headers=headers)
    assert response.status_code == 204
    assert stripe.subscriptions[sub]["status"] == "canceled"


def test_nothing_is_deleted_when_stripe_cannot_be_reached(
    api: TestClient, db: Connection, settings: Settings
) -> None:
    def down(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("down", request=request)

    settings.stripe_secret_key = SecretStr("sk_test_fake")
    client = StripeClient(settings, transport=httpx2.MockTransport(down))
    api.app.dependency_overrides[routes.get_stripe] = lambda: client  # type: ignore[attr-defined]
    headers = login(db)
    user = user_of(headers)
    _, domain = brand(db, user)
    customer(db, user)
    response = api.post("/api/account/delete", json={"confirm": domain}, headers=headers)
    assert response.status_code == 502
    assert db.execute("select 1 from auth.users where id = %s", (user,)).fetchone()


def test_without_a_brand_the_email_confirms(api: TestClient, db: Connection) -> None:
    headers = login(db)
    user = user_of(headers)
    response = api.post("/api/account/delete", json={"confirm": f"{user}@example.test"},
                        headers=headers)  # fmt: skip
    assert response.status_code == 204
    assert db.execute("select 1 from profiles where id = %s", (user,)).fetchone() is None


# Retention (FR-10.20, BR-49, FT-120) -------------------------------------------------------


def runs(db: Connection, shop: UUID) -> list[Any]:
    return [row[0] for row in db.execute(
        "select week from probe_runs where brand_id = %s order by week", (shop,)
    ).fetchall()]  # fmt: skip


def probe(db: Connection, shop: UUID, week: Any) -> None:
    prompt = insert(db, "prompts", brand_id=shop, text=f"q{uuid4().hex[:6]}",
                    normalized_text=f"q{uuid4().hex[:6]}", is_branded=False, source="user",
                    status="active", activated_at=NOW)  # fmt: skip
    insert(db, "probe_runs", brand_id=shop, prompt_id=prompt, engine="gemini", week=week,
           status="failed", error_code="provider_timeout")  # fmt: skip


@pytest.mark.parametrize("delete", [False, True])
def test_free_history_older_than_30_days_goes_only_when_enabled(
    db: Connection, database_url: str, delete: bool
) -> None:
    from kyro_api import retention

    free_user = user_of(login(db))
    paid_user = user_of(login(db))
    insert(db, "subscriptions", user_id=paid_user, plan_id="pro", provider="stripe",
           provider_subscription_id=f"sub_{uuid4().hex[:10]}", currency="USD", period="month",
           status="active", current_period_start=NOW - timedelta(days=3),
           current_period_end=NOW + timedelta(days=27))  # fmt: skip
    free_shop, _ = brand(db, free_user)
    paid_shop, _ = brand(db, paid_user)
    monday = NOW.date() - timedelta(days=NOW.weekday())  # Weeks start on Monday.
    old, recent = monday - timedelta(weeks=7), monday - timedelta(weeks=1)
    for shop in (free_shop, paid_shop):
        probe(db, shop, old)
        probe(db, shop, recent)
    with psycopg.connect(database_url, autocommit=True) as connection:
        swept = retention.run(connection, delete=delete)
    assert swept.rows["probe_runs"] >= 1
    assert runs(db, free_shop) == ([recent] if delete else [old, recent])
    assert runs(db, paid_shop) == [old, recent]  # Pro keeps history in full.


def test_failed_payment_events_lose_their_body_after_stripes_retry_window(
    db: Connection, database_url: str
) -> None:
    from kyro_api import retention

    old, fresh = f"evt_{uuid4().hex}", f"evt_{uuid4().hex}"
    for event_id, days in ((old, 5), (fresh, 1)):
        db.execute(
            "insert into webhook_events (provider, event_id, type, livemode, status, payload, "
            "received_at) values ('stripe', %s, 'invoice.paid', false, 'failed', '{}', %s)",
            (event_id, NOW - timedelta(days=days)),
        )
    with psycopg.connect(database_url, autocommit=True) as connection:
        retention.run(connection, delete=False)
    found = dict(db.execute(
        "select event_id, payload is null from webhook_events where event_id in (%s, %s)",
        (old, fresh),
    ).fetchall())  # fmt: skip
    assert found == {old: True, fresh: False}


def test_starter_keeps_six_calendar_months(db: Connection, database_url: str) -> None:
    from kyro_api import retention

    user = user_of(login(db))
    insert(db, "subscriptions", user_id=user, plan_id="starter", provider="stripe",
           provider_subscription_id=f"sub_{uuid4().hex[:10]}", currency="USD", period="month",
           status="active", current_period_start=NOW - timedelta(days=3),
           current_period_end=NOW + timedelta(days=27))  # fmt: skip
    shop, _ = brand(db, user)
    monday = NOW.date() - timedelta(days=NOW.weekday())
    old, kept = monday - timedelta(weeks=30), monday - timedelta(weeks=20)
    probe(db, shop, old)
    probe(db, shop, kept)
    with psycopg.connect(database_url, autocommit=True) as connection:
        retention.run(connection, delete=True)
    assert runs(db, shop) == [kept]


def test_the_cutoff_counts_calendar_months() -> None:
    from kyro_api.retention import _cutoff

    assert _cutoff(datetime(2026, 8, 31, tzinfo=UTC), None, 6) == datetime(2026, 2, 28, tzinfo=UTC)
    assert _cutoff(datetime(2026, 3, 15, tzinfo=UTC), None, 6) == datetime(2025, 9, 15, tzinfo=UTC)
    assert _cutoff(datetime(2026, 3, 15, tzinfo=UTC), 30, None) == datetime(2026, 2, 13, tzinfo=UTC)
    assert _cutoff(NOW, None, None) is None


# Tables keyed by user that the export leaves out on purpose: operations data, not the customer's.
NOT_EXPORTED = {
    "admin_roles",  # Kyro team roles.
    "email_log",  # The outbox: kind and status only, no address or text.
    "entitlement_overrides",  # Team adjustments; the effect shows in the exported plan and credits.
    "llm_calls",  # Cost accounting per provider call.
    "oauth_states",  # Short-lived sign-in state.
    "spend_counters",  # Spend caps (BR-30).
}


def test_every_table_keyed_by_user_is_exported(db: Connection) -> None:
    """BR-17: a new table with a user_id column must be added to the export or named here."""
    from kyro_api.account_data import BY_USER

    keyed = {
        name
        for (name,) in db.execute(
            "select distinct c.table_name from information_schema.columns c "
            "join information_schema.tables t using (table_schema, table_name) "
            "where c.table_schema = 'public' and c.column_name = 'user_id' "
            "and t.table_type = 'BASE TABLE'"
        ).fetchall()
    }
    missing = keyed - set(BY_USER) - NOT_EXPORTED
    assert sorted(missing) == [], sorted(missing)
