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


@pytest.fixture
def stripe_calls(api: TestClient, settings: Settings) -> list[httpx2.Request]:
    calls: list[httpx2.Request] = []

    def answer(request: httpx2.Request) -> httpx2.Response:
        calls.append(request)
        return httpx2.Response(200, json={"id": "sub_x", "livemode": False, "status": "canceled"})

    settings.stripe_secret_key = SecretStr("sk_test_fake")
    client = StripeClient(settings, transport=httpx2.MockTransport(answer))
    api.app.dependency_overrides[routes.get_stripe] = lambda: client  # type: ignore[attr-defined]
    return calls


def test_delete_needs_the_domain_typed(api: TestClient, db: Connection) -> None:
    headers = login(db)
    brand(db, user_of(headers))
    response = api.post("/api/account/delete", json={"confirm": "wrong.example"}, headers=headers)
    assert code(response) == (400, "confirm_mismatch")
    assert db.execute("select 1 from profiles where id = %s", (user_of(headers),)).fetchone()


def test_delete_removes_every_row_and_keeps_invoices_without_the_user(
    api: TestClient, db: Connection, stripe_calls: list[httpx2.Request]
) -> None:
    headers = login(db)
    user = user_of(headers)
    shop, domain = brand(db, user)
    insert(db, "prompts", brand_id=shop, text="q", normalized_text="q", is_branded=False,
           source="user", status="active", activated_at=NOW)  # fmt: skip
    sub = f"sub_{uuid4().hex[:10]}"
    insert(db, "subscriptions", user_id=user, plan_id="starter", provider="stripe",
           provider_subscription_id=sub, currency="USD", period="month", status="active",
           current_period_start=NOW - timedelta(days=3),
           current_period_end=NOW + timedelta(days=27))  # fmt: skip
    invoice = f"in_{uuid4().hex[:10]}"
    insert(db, "invoices", user_id=user, provider="stripe", provider_invoice_id=invoice,
           livemode=False, currency="USD", amount_minor=1900, status="paid",
           issued_at=NOW)  # fmt: skip
    response = api.post("/api/account/delete", json={"confirm": domain.upper()}, headers=headers)
    assert response.status_code == 204
    # Stripe stops billing first.
    assert [(r.method, r.url.path) for r in stripe_calls] == [
        ("DELETE", f"/v1/subscriptions/{sub}")
    ]
    assert db.execute("select 1 from auth.users where id = %s", (user,)).fetchone() is None
    assert db.execute("select 1 from brands where id = %s", (shop,)).fetchone() is None
    assert db.execute("select 1 from prompts where brand_id = %s", (shop,)).fetchone() is None
    assert db.execute("select 1 from subscriptions where provider_subscription_id = %s",
                      (sub,)).fetchone() is None  # fmt: skip
    assert db.execute("select user_id from invoices where provider_invoice_id = %s",
                      (invoice,)).fetchone() == (None,)  # fmt: skip


def test_nothing_is_deleted_when_stripe_cannot_stop_the_plan(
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
    insert(db, "subscriptions", user_id=user, plan_id="starter", provider="stripe",
           provider_subscription_id=f"sub_{uuid4().hex[:10]}", currency="USD", period="month",
           status="active", current_period_start=NOW - timedelta(days=3),
           current_period_end=NOW + timedelta(days=27))  # fmt: skip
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
