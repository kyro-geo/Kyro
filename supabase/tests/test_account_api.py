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
    assert catalog["test_mode"] is True  # The pricing page says no real payment is taken.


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
    # The first brand started the trial; this test is about Free.
    db.execute("update subscriptions set status = 'ended' where user_id = %s", (user_of(headers),))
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


def test_usage_equals_the_ledger(api: TestClient, db: Connection, queue: Jobs) -> None:
    """FT-97, FT-108: each number on the Usage tab is a sum of ledger rows for the cycle."""
    from kyro_api import credits
    from kyro_api.entitlements import load

    headers = login(db)
    user = user_of(headers)
    subscribe(db, user, "starter")
    brand = create(api, headers)["id"]
    rights = load(db, user)
    first = credits.run_metered(
        db, rights, brand_id=brand, action="article", quantity=1, key="a",
        generate=lambda: "x", save=lambda c, r: None,
    )  # fmt: skip
    credits.run_metered(
        db, rights, brand_id=brand, action="rewrite_section", quantity=1, key="b",
        generate=lambda: "x", save=lambda c, r: None,
    )  # fmt: skip
    credits.refund(db, first.reservation.id, "all_edits_rejected")
    credits.reserve(db, rights, brand_id=brand, action="suggest_metadata", quantity=1, key="c")
    now = datetime.now(UTC)
    db.execute(
        "select private.grant_credits(%s, 'top_up', 10, %s, %s, 'top-up 1')",
        (user, now - timedelta(minutes=1), now + timedelta(days=365)),
    )
    usage = api.get("/api/account/usage", headers=headers).json()
    assert usage["credits"]["monthly"] == 20
    assert usage["credits"]["charged"] == 2
    assert usage["credits"]["held"] == 1
    assert usage["credits"]["monthly_left"] == 17
    assert usage["credits"]["left"] == 27
    assert [(g["kind"], g["left"]) for g in usage["credits"]["extra"]] == [("top_up", 10)]
    ledger = db.execute(
        "select sum(remaining) from credit_grants where user_id = %s", (user,)
    ).fetchone()
    assert ledger == (usage["credits"]["left"],)
    assert [(a["action"], a["state"]) for a in usage["recent"]] == [
        ("suggest_metadata", "reserved"),
        ("rewrite_section", "charged"),
        ("article", "refunded"),
    ]
    assert usage["brands"] == {"used": 1, "limit": 1}
    assert usage["scans_today"] == {"used": 1, "limit": 5}
    assert usage["questions"]["limit"] == 15
    assert usage["spot_checks"] == {"used": 0, "limit": 4}


def test_usage_counts_this_weeks_stored_answers(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    headers = login(db)
    user = user_of(headers)
    subscribe(db, user, "starter")
    brand = create(api, headers)["id"]
    insert(db, "competitors", brand_id=brand, domain="rival.example", name="Rival")
    prompt = insert(db, "prompts", brand_id=brand, text="Who files taxes?",
                    normalized_text="who files taxes", status="active",
                    source="user", is_branded=False, activated_at=datetime.now(UTC))  # fmt: skip
    week = api.get("/api/account/usage", headers=headers).json()["week"]
    stored = {"status": "succeeded", "model_id": "m", "answer_text": "a",
              "answered_at": datetime.now(UTC)}  # fmt: skip
    for number, values in enumerate(
        [{"week": week, **stored}, {"week": week, **stored}, {"week": week, "status": "failed"},
         {"week": datetime.fromisoformat(week).date() - timedelta(days=7), **stored}], 1,
    ):  # fmt: skip
        insert(db, "probe_runs", brand_id=brand, prompt_id=prompt, engine="gemini",
               run_no=number, **values)  # fmt: skip
    usage = api.get("/api/account/usage", headers=headers).json()
    assert [(e["engine"], e["answers"]) for e in usage["engine_answers"]] == [("gemini", 2)]
    assert usage["competitors"] == {"used": 1, "limit": 2}
    assert usage["pages_per_scan"] == 50
    other = api.get("/api/account/usage", headers=login(db)).json()
    assert other["engine_answers"] == [] and other["competitors"]["used"] == 0


def test_free_usage_has_no_credits(api: TestClient, db: Connection) -> None:
    usage = api.get("/api/account/usage", headers=login(db)).json()
    assert usage["credits"]["left"] == 0
    assert usage["recent"] == []


def test_usage_after_an_upgrade_shows_the_new_allowance(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    from kyro_api import credits
    from kyro_api.entitlements import load

    headers = login(db)
    user = user_of(headers)
    subscribe(db, user, "starter")
    credits.ensure_monthly_credits(db, load(db, user))
    db.execute("update subscriptions set status = 'ended' where user_id = %s", (user,))
    subscribe(db, user, "pro")
    usage = api.get("/api/account/usage", headers=headers).json()
    assert usage["credits"]["monthly"] == usage["credits"]["monthly_left"] == 60
