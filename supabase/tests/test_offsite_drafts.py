"""Off-Site drafts: the plan's monthly cap through the entitlement service, no credits, the live
checks and the fact guard (FR-7.1, FR-7.4, BR-25, BR-38, BR-46, FT-71, FT-104, D-090)."""

from typing import Any

import psycopg
from conftest import Jobs
from fastapi.testclient import TestClient
from seed import insert
from test_brands_api import code, login, prepare
from test_offsite import gap_fixture, on_free, user_of
from test_spot_checks import on_starter

Connection = psycopg.Connection[Any]
GAP = "icap-directory.example"


def ready_brand(
    api: TestClient, db: Connection, *, free: bool = False
) -> tuple[str, dict[str, str]]:
    headers = login(db)
    if not free:
        on_starter(db, headers)
    path = prepare(api, headers)
    if free:
        on_free(db, headers)
    brand = path.rsplit("/", 1)[1]
    gap_fixture(db, brand)
    fact = "We handle statutory audit and tax filing for companies across Lahore."
    insert(db, "evidence_items", brand_id=brand, source="user", text=fact)
    return path, headers


def used(db: Connection, headers: dict[str, str]) -> int:
    row = db.execute(
        "select coalesce(sum(amount), 0) from usage_events where user_id = %s "
        "and metric = 'offsite_drafts_month' and released_at is null",
        (user_of(headers),),
    ).fetchone()
    return int(row[0]) if row else 0


def draft(api: TestClient, path: str, headers: dict[str, str], **more: Any) -> Any:
    return api.post(f"{path}/offsite/drafts", json={"section": "gap", "target": GAP} | more,
                    headers=headers)  # fmt: skip


def test_free_cannot_draft(api: TestClient, db: Connection, queue: Jobs) -> None:
    path, headers = ready_brand(api, db, free=True)
    refused = draft(api, path, headers)
    assert code(refused) == (402, "draft_limit")
    assert refused.json()["detail"]["required_plan"] == "starter"
    assert db.execute("select count(*) from drafts").fetchone() == (0,)
    assert used(db, headers) == 0
    allowance = api.get(f"{path}/offsite/allowance", headers=headers).json()
    assert (allowance["drafts_limit"], allowance["required_plan"]) == (0, "starter")


def test_a_listing_draft_counts_once_and_uses_no_credit(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    path, headers = ready_brand(api, db)
    credits_before = db.execute("select count(*) from credit_reservations").fetchone()
    made = draft(api, path, headers)
    assert made.status_code == 201, made.text
    body = made.json()
    assert (body["kind"], body["target"], body["reused"]) == ("listing", GAP, False)
    assert "We handle statutory audit and tax filing" in body["body"]
    assert "[ADD PHONE]" in body["body"]
    checks = {c["id"]: c["passed"] for c in body["checks"]}
    assert checks == {"facts": True, "claims": True, "placeholders": False}
    assert body["ready"] is False
    assert (body["allowance"]["drafts_used"], body["allowance"]["drafts_limit"]) == (1, 30)
    # The same draft again: returned, not counted.
    again = draft(api, path, headers)
    assert (again.status_code, again.json()["id"], again.json()["reused"]) == (
        200, body["id"], True,
    )  # fmt: skip
    assert used(db, headers) == 1
    # Another language is another draft.
    assert draft(api, path, headers, language="ur-Latn").status_code == 201
    assert used(db, headers) == 2
    assert db.execute("select count(*) from credit_reservations").fetchone() == credits_before
    media = draft(api, path, headers, target="brecorder.com").json()
    assert media["kind"] == "outreach" and "[ADD CONTACT NAME AND EMAIL]" in media["body"]
    assert code(draft(api, path, headers, target="yelp.com")) == (404, "gap_not_found")


def test_edits_are_checked_again_for_free(api: TestClient, db: Connection, queue: Jobs) -> None:
    """FT-71: a draft with "#1" fails its live check. An edit counts nothing."""
    path, headers = ready_brand(api, db)
    made = draft(api, path, headers).json()
    url = f"{path}/offsite/drafts/{made['id']}"
    edited = api.put(url, json={"body": "Business name: Example Dental\nThe #1 firm in Lahore."},
                     headers=headers).json()  # fmt: skip
    assert "checks" in edited, edited
    checks = {c["id"]: c for c in edited["checks"]}
    assert checks["claims"]["passed"] is False and checks["claims"]["detail"] == "#1"
    invented = api.put(url, json={"body": "Business name: Example Dental\nServing 500 clients."},
                       headers=headers).json()  # fmt: skip
    assert {c["id"]: c["passed"] for c in invented["checks"]}["facts"] is False
    clean = api.put(url, json={"body": "Business name: Example Dental\nWe handle statutory audit "
                               "and tax filing for companies across Lahore."},
                    headers=headers).json()  # fmt: skip
    assert clean["ready"] is True
    stored = db.execute("select body, status from drafts where id = %s", (made["id"],)).fetchone()
    assert stored is not None and stored[1] == "ready" and "statutory audit" in stored[0]
    assert used(db, headers) == 1
    other = login(db)
    assert api.put(url, json={"body": "x"}, headers=other).status_code == 404


def test_at_the_monthly_cap_drafting_pauses(api: TestClient, db: Connection, queue: Jobs) -> None:
    """FT-104: Starter at 30 drafts: paused with the upgrade path; nothing saved or counted."""
    path, headers = ready_brand(api, db)
    start = api.get(f"{path}/offsite/allowance", headers=headers).json()
    assert (start["drafts_used"], start["drafts_limit"]) == (0, 30)
    for i in range(30):
        insert(db, "usage_events", user_id=user_of(headers), metric="offsite_drafts_month",
               period_start=start["period_start"], amount=1,
               idempotency_key=f"fixture-{i}")  # fmt: skip
    refused = draft(api, path, headers)
    assert code(refused) == (402, "draft_limit")
    assert refused.json()["detail"]["required_plan"] == "pro"
    assert db.execute("select count(*) from drafts").fetchone() == (0,)
    assert used(db, headers) == 30


def test_customers_cannot_write_drafts_directly(db: Connection) -> None:
    grants = db.execute(
        "select privilege_type from information_schema.role_table_grants "
        "where grantee = 'kyro_user' and table_name = 'drafts'"
    ).fetchall()
    assert grants == [("SELECT",)]
