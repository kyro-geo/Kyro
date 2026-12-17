"""The plan routes, and the entitlement service behind existing actions (FT-24, FT-107, FT-114)."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import jwt
import psycopg
from conftest import Jobs
from fastapi.testclient import TestClient
from seed import insert
from test_brands_api import PROFILE, code, create, login, prepare

Connection = psycopg.Connection[Any]


def user_of(headers: dict[str, str]) -> UUID:
    claims = jwt.decode(headers["Authorization"].split()[1], options={"verify_signature": False})
    return UUID(claims["sub"])


def subscribe(db: Connection, user: UUID, plan: str) -> None:
    now = datetime.now(UTC)
    insert(
        db, "subscriptions", user_id=user, plan_id=plan, status="active", provider="stripe",
        currency="USD", period="month", current_period_start=now - timedelta(days=3),
        current_period_end=now + timedelta(days=28),
    )  # fmt: skip


def test_the_plans_are_public_and_come_from_configuration(api: TestClient) -> None:
    catalog = api.get("/api/plans").json()
    assert [plan["id"] for plan in catalog["plans"]] == ["free", "starter", "pro", "agency"]
    pro = catalog["plans"][2]
    assert pro["limits"]["questions"] == 40
    assert {"currency": "PKR", "period": "month", "amount_minor": 999900} in pro["prices"]
    assert catalog["credit_costs"]["rewrite_section"] == 2
    assert [a["id"] for a in catalog["add_ons"]] == ["credits_10", "questions_25"]


def test_entitlements_need_a_login(api: TestClient) -> None:
    assert code(api.get("/api/account/entitlements")) == (401, "not_signed_in")


def test_a_new_account_is_on_free(api: TestClient, db: Connection) -> None:
    rights = api.get("/api/account/entitlements", headers=login(db)).json()
    assert rights["plan"] == {"id": "free", "name": "Free"}
    assert rights["source"] == "free"
    assert rights["limits"]["questions"] == 10
    assert rights["features"]["share_of_voice"] is False


def test_the_browser_cannot_choose_its_plan(api: TestClient, db: Connection, queue: Jobs) -> None:
    """Whatever the request says, the server reads the plan from the database."""
    headers = login(db) | {"X-Plan": "agency", "Cookie": "plan=agency"}
    path = prepare(api, headers)
    many = {"questions": [f"Question number {n} about dentists" for n in range(11)], "plan": "pro"}
    response = api.put(f"{path}/prompts", json=many, headers=headers)
    # The body is refused for its extra field before any limit; without it, the limit refuses.
    assert response.status_code == 422
    del many["plan"]
    response = api.put(f"{path}/prompts", json=many, headers=headers)
    assert code(response) == (402, "question_limit")
    assert response.json()["detail"]["required_plan"] == "starter"


def test_a_paid_plan_raises_the_limits_of_existing_actions(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    headers = login(db)
    subscribe(db, user_of(headers), "pro")
    assert api.get("/api/account/entitlements", headers=headers).json()["plan"]["id"] == "pro"
    path = prepare(api, headers)
    many = {"questions": [f"Question number {n} about dentists" for n in range(40)]}
    assert api.put(f"{path}/prompts", json=many, headers=headers).status_code == 200
    many["questions"].append("One question too many about dentists")
    response = api.put(f"{path}/prompts", json=many, headers=headers)
    assert code(response) == (402, "question_limit")
    assert response.json()["detail"]["required_plan"] == "agency"
    brand = create(api, headers, "pro.example.com")
    crawl = db.execute(
        "select page_limit from crawls where brand_id = %s", (brand["id"],)
    ).fetchone()
    assert crawl == (100,)


def test_agency_brands_share_one_pool_of_questions(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    """Table 3.3: Agency has 75 questions, shared by its brands."""
    headers = login(db)
    subscribe(db, user_of(headers), "agency")
    first = prepare(api, headers)
    many = {"questions": [f"Question number {n} about dentists" for n in range(70)]}
    assert api.put(f"{first}/prompts", json=many, headers=headers).status_code == 200
    # Measured, so a new address adds a brand instead of replacing this one.
    assert api.post(f"{first}/measure", headers=headers).status_code == 202
    second = f"/api/brands/{create(api, headers, 'second.example.com')['id']}"
    response = api.put(f"{second}/profile", json=PROFILE, headers=headers)
    assert response.status_code == 200
    # Only 5 are left, so the suggestions stop at 5.
    assert len(api.get(f"{second}/prompts", headers=headers).json()["questions"]) == 5
    six = {"questions": [f"Another question {n} about dentists" for n in range(6)]}
    response = api.put(f"{second}/prompts", json=six, headers=headers)
    assert code(response) == (402, "question_limit")
    five = {"questions": six["questions"][:5]}
    assert api.put(f"{second}/prompts", json=five, headers=headers).status_code == 200
