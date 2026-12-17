"""The internal admin console's API (CLAUDE.md Section 8, D-038)."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from seed import create_user
from test_brands_api import token

Connection = psycopg.Connection[Any]
TODAY = datetime.now(UTC).date()


def account(db: Connection) -> UUID:
    user = create_user(db)
    db.execute("update auth.users set confirmed_at = now() where id = %s", (user,))
    return user


def admin(db: Connection, role: str) -> UUID:
    user = account(db)
    db.execute("insert into admin_roles (user_id, role) values (%s, %s)", (user, role))
    return user


def auth(user: UUID) -> dict[str, str]:
    return {"Authorization": f"Bearer {token(user)}"}


def brand_of(db: Connection, user: UUID) -> UUID:
    row = db.execute(
        "insert into brands (user_id, domain) values (%s, 'shop.example') returning id", (user,)
    ).fetchone()
    assert row
    return UUID(str(row[0]))


def audit_rows(db: Connection, actor: UUID) -> list[tuple[Any, ...]]:
    return db.execute(
        "select action, target_type, target_id, detail from audit_log where actor_id = %s"
        " order by id",
        (actor,),
    ).fetchall()


READS = ["/me", "/users", "/spend", "/providers", "/jobs/failed", "/alerts", "/flags", "/audit",
         "/tickets"]  # fmt: skip


@pytest.mark.parametrize("path", READS)
def test_a_customer_gets_404_so_the_console_does_not_show(
    api: TestClient, db: Connection, path: str
) -> None:
    response = api.get(f"/api/admin{path}", headers=auth(account(db)))
    assert response.status_code == 404


@pytest.mark.parametrize("path", READS)
def test_nobody_signed_out_gets_in(api: TestClient, path: str) -> None:
    assert api.get(f"/api/admin{path}").status_code == 401


@pytest.mark.parametrize("path", READS)
def test_a_viewer_reads_everything(api: TestClient, db: Connection, path: str) -> None:
    assert api.get(f"/api/admin{path}", headers=auth(admin(db, "viewer"))).status_code == 200


def test_a_viewer_cannot_change_anything(api: TestClient, db: Connection) -> None:
    viewer = auth(admin(db, "viewer"))
    customer = account(db)
    calls = [
        ("put", "/flags/anything", {"enabled": True}),
        ("post", f"/jobs/crawl/{uuid4()}/retry", None),
        ("post", "/alerts/1/resolve", None),
        ("post", f"/users/{customer}/credits",
         {"credits": 5, "reason": "support", "idempotency_key": str(uuid4())}),
    ]  # fmt: skip
    for method, path, body in calls:
        response = api.request(method, f"/api/admin{path}", json=body, headers=viewer)
        assert response.status_code == 404, path


def test_an_operator_cannot_grant_credits(api: TestClient, db: Connection) -> None:
    customer = account(db)
    response = api.post(
        f"/api/admin/users/{customer}/credits",
        json={"credits": 5, "reason": "support", "idempotency_key": str(uuid4())},
        headers=auth(admin(db, "operator")),
    )
    assert response.status_code == 404


def test_the_user_list_shows_plan_brands_and_credits(api: TestClient, db: Connection) -> None:
    viewer = admin(db, "viewer")
    customer = account(db)
    brand_of(db, customer)
    found = api.get(
        "/api/admin/users", params={"search": str(customer)[:13]}, headers=auth(viewer)
    ).json()
    [user] = found["users"]
    assert (user["id"], user["plan"], user["brands"], user["credits_left"], user["confirmed"]) == (
        str(customer), "free", 1, 0, True,
    )  # fmt: skip
    assert found["by_plan"] == {"free": 1}


def test_credits_are_granted_once_per_form_and_audited(api: TestClient, db: Connection) -> None:
    owner = admin(db, "owner")
    customer = account(db)
    body = {"credits": 10, "reason": "provider outage", "idempotency_key": str(uuid4())}
    first = api.post(f"/api/admin/users/{customer}/credits", json=body, headers=auth(owner))
    again = api.post(f"/api/admin/users/{customer}/credits", json=body, headers=auth(owner))
    assert first.status_code == again.status_code == 200
    assert first.json()["grant_id"] == again.json()["grant_id"]
    balance = db.execute(
        "select sum(amount) from credit_entries where user_id = %s", (customer,)
    ).fetchone()
    assert balance == (10,)
    kind = db.execute("select kind from credit_grants where user_id = %s", (customer,)).fetchall()
    assert kind == [("adjustment",)]
    [(action, target, target_id, detail)] = audit_rows(db, owner)
    assert (action, target, target_id) == ("credits.grant", "user", str(customer))
    assert detail == {"grant_id": first.json()["grant_id"], "credits": 10,
                      "reason": "provider outage"}  # fmt: skip


def test_a_reused_form_with_other_credits_is_refused(api: TestClient, db: Connection) -> None:
    owner = auth(admin(db, "owner"))
    customer = account(db)
    key = str(uuid4())
    path = f"/api/admin/users/{customer}/credits"
    api.post(path, json={"credits": 10, "reason": "outage", "idempotency_key": key}, headers=owner)
    response = api.post(
        path, json={"credits": 50, "reason": "outage", "idempotency_key": key}, headers=owner
    )
    assert response.status_code == 409
    assert db.execute(
        "select sum(amount) from credit_entries where user_id = %s", (customer,)
    ).fetchone() == (10,)


@pytest.mark.parametrize("credits", [0, -5, 501])
def test_credit_amounts_out_of_range_are_refused(
    api: TestClient, db: Connection, credits: int
) -> None:
    response = api.post(
        f"/api/admin/users/{account(db)}/credits",
        json={"credits": credits, "reason": "outage", "idempotency_key": str(uuid4())},
        headers=auth(admin(db, "owner")),
    )
    assert response.status_code == 422


def test_credits_for_an_unknown_user_are_404(api: TestClient, db: Connection) -> None:
    response = api.post(
        f"/api/admin/users/{uuid4()}/credits",
        json={"credits": 5, "reason": "outage", "idempotency_key": str(uuid4())},
        headers=auth(admin(db, "owner")),
    )
    assert response.status_code == 404


def test_a_failed_crawl_is_retried_once_and_audited(
    api: TestClient, db: Connection, queue: Any
) -> None:
    operator = admin(db, "operator")
    brand = brand_of(db, account(db))
    row = db.execute(
        "insert into crawls (brand_id, trigger, page_limit, status, error_code)"
        " values (%s, 'setup', 10, 'failed', 'blocked') returning id",
        (brand,),
    ).fetchone()
    assert row
    crawl = row[0]
    failed = api.get("/api/admin/jobs/failed", headers=auth(operator)).json()
    assert [(job["kind"], job["id"], job["error_code"]) for job in failed] == [
        ("crawl", str(crawl), "blocked")
    ]
    path = f"/api/admin/jobs/crawl/{crawl}/retry"
    assert api.post(path, headers=auth(operator)).status_code == 202
    assert api.post(path, headers=auth(operator)).status_code == 409  # A double click queues once.
    assert queue.sent == [("kyro.crawl", str(crawl))]
    assert db.execute("select status from crawls where id = %s", (crawl,)).fetchone() == ("queued",)
    assert [r[0] for r in audit_rows(db, operator)] == ["job.retry"]


def test_a_retry_with_the_queue_down_says_so(api: TestClient, db: Connection, queue: Any) -> None:
    operator = admin(db, "operator")
    brand = brand_of(db, account(db))
    row = db.execute(
        "insert into crawls (brand_id, trigger, page_limit, status) values"
        " (%s, 'setup', 10, 'failed') returning id",
        (brand,),
    ).fetchone()
    assert row
    queue.down = True
    response = api.post(f"/api/admin/jobs/crawl/{row[0]}/retry", headers=auth(operator))
    assert response.status_code == 503


def test_flags_change_only_when_they_exist_and_are_audited(api: TestClient, db: Connection) -> None:
    operator = admin(db, "operator")
    key = f"test_flag_{uuid4().hex[:8]}"
    db.execute("insert into feature_flags (key, description) values (%s, 'A test.')", (key,))
    try:
        response = api.put(f"/api/admin/flags/{key}", json={"enabled": True},
                           headers=auth(operator))  # fmt: skip
        assert (response.status_code, response.json()["enabled"]) == (200, True)
        missing = api.put("/api/admin/flags/no_such_flag", json={"enabled": True},
                          headers=auth(operator))  # fmt: skip
        assert missing.status_code == 404
        assert audit_rows(db, operator) == [
            ("flag.set", "feature_flag", key, {"from": False, "to": True})
        ]
    finally:
        db.execute("delete from feature_flags where key = %s", (key,))


def test_an_alert_is_resolved_once(api: TestClient, db: Connection) -> None:
    operator = admin(db, "operator")
    row = db.execute(
        "select private.raise_alert('test_alert', %s, 'A test.')", (str(uuid4()),)
    ).fetchone()
    assert row
    alert = row[0]
    try:
        listed = api.get("/api/admin/alerts", headers=auth(operator)).json()
        assert alert in [a["id"] for a in listed]
        path = f"/api/admin/alerts/{alert}/resolve"
        assert api.post(path, headers=auth(operator)).status_code == 204
        assert api.post(path, headers=auth(operator)).status_code == 409
        assert db.execute(
            "select resolved_by from ops_alerts where id = %s", (alert,)
        ).fetchone() == (operator,)
    finally:
        db.execute("delete from ops_alerts where id = %s", (alert,))


def test_spend_is_summed_by_day_provider_and_customer(api: TestClient, db: Connection) -> None:
    viewer = admin(db, "viewer")
    customer = account(db)
    provider = f"test-{uuid4().hex[:6]}"
    yesterday = TODAY - timedelta(days=1)
    for cost, status, day in [("0.01", "succeeded", yesterday), ("0.02", "failed", yesterday),
                              ("0.04", "succeeded", TODAY)]:  # fmt: skip
        db.execute(
            "insert into llm_calls (user_id, provider, model_id, purpose, cost_usd, status,"
            " spend_day) values (%s, %s, 'm-1', 'probe', %s, %s, %s)",
            (customer, provider, cost, status, day),
        )
    try:
        spend = api.get("/api/admin/spend", headers=auth(viewer)).json()
        mine = {(d["day"], d["calls"], d["failed"], d["cost_usd"])
                for d in spend["by_day"] if d["provider"] == provider}  # fmt: skip
        assert mine == {(yesterday.isoformat(), 2, 1, "0.030000"),
                        (TODAY.isoformat(), 1, 0, "0.040000")}  # fmt: skip
        [top] = [c for c in spend["by_customer"] if c["user_id"] == str(customer)]
        assert (top["calls"], top["cost_usd"]) == (3, "0.070000")
        health = {p["provider"]: p for p in api.get("/api/admin/providers",
                                                    headers=auth(viewer)).json()}  # fmt: skip
        assert (health[provider]["calls"], health[provider]["failed"]) == (3, 1)
    finally:
        db.execute("delete from llm_calls where provider = %s", (provider,))


def test_nothing_personal_goes_into_the_audit_log_from_a_retry(
    api: TestClient, db: Connection
) -> None:
    """The audit log holds IDs only (operations migration: 'Never personal data')."""
    operator = admin(db, "operator")
    customer = account(db)
    brand = brand_of(db, customer)
    row = db.execute(
        "insert into crawls (brand_id, trigger, page_limit, status) values"
        " (%s, 'setup', 10, 'failed') returning id",
        (brand,),
    ).fetchone()
    assert row
    api.post(f"/api/admin/jobs/crawl/{row[0]}/retry", headers=auth(operator))
    text = str(audit_rows(db, operator))
    assert "example.test" not in text and "shop.example" not in text


def test_two_clicks_at_once_grant_once_and_audit_once(api: TestClient, db: Connection) -> None:
    """The ledger locks the account row until the transaction ends, so the audit check is safe."""
    owner = admin(db, "owner")
    customer = account(db)
    body = {"credits": 7, "reason": "outage", "idempotency_key": str(uuid4())}
    path = f"/api/admin/users/{customer}/credits"
    with ThreadPoolExecutor(max_workers=4) as pool:
        codes = list(pool.map(lambda _: api.post(path, json=body, headers=auth(owner)).status_code,
                              range(4)))  # fmt: skip
    assert codes == [200] * 4
    assert db.execute(
        "select sum(amount) from credit_entries where user_id = %s", (customer,)
    ).fetchone() == (7,)
    assert [r[0] for r in audit_rows(db, owner)] == ["credits.grant"]


def test_the_script_grants_changes_and_removes_a_role(database_url: str, db: Connection) -> None:
    from grant_admin import grant

    user = account(db)
    email = f"{user}@example.test"
    grant(database_url, email.upper(), "viewer")
    grant(database_url, email, "owner")
    assert db.execute("select role from admin_roles where user_id = %s", (user,)).fetchone() == (
        "owner",
    )
    grant(database_url, email, None)
    assert db.execute("select from admin_roles where user_id = %s", (user,)).fetchone() is None
    logged = db.execute(
        "select actor_id, detail->>'role' from audit_log where target_id = %s order by id",
        (str(user),),
    ).fetchall()
    assert logged == [(None, "viewer"), (None, "owner"), (None, None)]
    with pytest.raises(SystemExit):
        grant(database_url, "nobody@example.test", "viewer")
