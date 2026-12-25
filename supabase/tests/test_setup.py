"""Setup (FR-2.1, FR-2.12, FR-2.14, D-116): advanced details, questions in topics, and the steps
after the first measurement."""

from typing import Any

import psycopg
import pytest
from conftest import Jobs
from fastapi.testclient import TestClient
from test_brands_api import code, create, login, prepare
from test_spot_checks import on_starter

Connection = psycopg.Connection[Any]
DETAILS = {
    "name": "Example Tax", "city": "Lahore", "country": "PK", "services": ["tax filing", "audit"],
    "customers": "small businesses", "founded_year": 2004, "known_competitors": ["Rival Tax"],
}  # fmt: skip
PROFILE = {"name": "Example Tax", "category": "accountants", "city": "Lahore", "country": "PK"}


def with_details(
    api: TestClient, headers: dict[str, str], details: dict[str, Any] | None = None
) -> str:
    brand = create(api, headers)
    body = {"url": brand["domain"], "details": details or DETAILS, "accept_terms": True}
    response = api.post("/api/brands", json=body, headers=headers)
    assert response.status_code == 201, response.text
    assert response.json()["id"] == brand["id"]
    return f"/api/brands/{brand['id']}"


def facts(db: Connection, path: str) -> set[str]:
    rows = db.execute(
        "select text from evidence_items where brand_id = %s and source = 'user' "
        "and deleted_at is null",
        (path.rsplit("/", 1)[1],),
    )
    return {text for (text,) in rows}


def test_advanced_details_are_kept_and_become_the_owners_facts(
    api: TestClient, db: Connection
) -> None:
    headers = login(db)
    path = with_details(api, headers)
    brand = api.get(path, headers=headers).json()
    assert {key: brand[key] for key in DETAILS} == DETAILS
    assert brand["setup_finished"] is False
    assert facts(db, path) == set()  # The owner has not confirmed the profile yet.

    api.put(f"{path}/profile", json=PROFILE, headers=headers).raise_for_status()
    said = {"Services: tax filing, audit.", "Customers: small businesses.", "Founded in 2004."}
    assert facts(db, path) == said
    # Changed, and changed back: always one fact of each kind.
    changed = PROFILE | {"services": ["payroll"]}
    api.put(f"{path}/profile", json=changed, headers=headers).raise_for_status()
    assert facts(db, path) == (said - {"Services: tax filing, audit."}) | {"Services: payroll."}
    api.put(
        f"{path}/profile", json=PROFILE | {"services": DETAILS["services"]}, headers=headers
    ).raise_for_status()
    assert facts(db, path) == said


def test_an_emptied_box_does_not_wipe_a_confirmed_name(api: TestClient, db: Connection) -> None:
    headers = login(db)
    path = with_details(api, headers)
    api.put(f"{path}/profile", json=PROFILE, headers=headers).raise_for_status()
    with_details(api, headers, {"services": ["audit"]})
    brand = api.get(path, headers=headers).json()
    assert (brand["name"], brand["services"], brand["customers"]) == (
        "Example Tax",
        ["audit"],
        None,
    )


@pytest.mark.parametrize(
    "bad",
    [{"country": "ZZ"}, {"founded_year": 20}, {"services": ["x"] * 3}, {"services": ["ab"] * 11},
     {"customers": "a\x00b"}],
)  # fmt: skip
def test_details_are_checked(api: TestClient, db: Connection, bad: dict[str, Any]) -> None:
    body = {"url": "details.example.com", "details": bad, "accept_terms": True}
    assert api.post("/api/brands", json=body, headers=login(db)).status_code == 422


def test_questions_come_in_topics_with_the_plans_number_chosen(
    api: TestClient, db: Connection
) -> None:
    headers = login(db)
    on_starter(db, headers)
    path = with_details(api, headers)
    api.put(f"{path}/profile", json=PROFILE, headers=headers).raise_for_status()
    listed = api.get(f"{path}/prompts", headers=headers).json()
    assert len(listed["questions"]) == listed["limit"] == 15
    assert len(listed["questions"]) + len(listed["ideas"]) == 50
    topics = {row["topic"] for row in [*listed["questions"], *listed["ideas"]]}
    assert {"tax filing", "audit", "Finding accountants", "Prices"} <= topics
    # Every service is in the recommended set.
    assert {"tax filing", "audit"} <= {q["topic"] for q in listed["questions"]}

    # One of Kyro's ideas instead of a recommended question, and one of the owner's own.
    idea = listed["ideas"][0]
    wanted = [q["text"] for q in listed["questions"][:3]]
    body = [*wanted, idea["text"], {"text": "Who can file my FBR return?", "topic": "tax filing"}]
    saved = api.put(f"{path}/prompts", json={"questions": body}, headers=headers).json()
    assert [(q["text"], q["topic"], q["own"]) for q in saved["questions"][3:]] == [
        (idea["text"], idea["topic"], False),
        ("Who can file my FBR return?", "tax filing", True),
    ]
    stages = db.execute(
        "select source, funnel_stage is null from prompts where text = any(%s) order by source",
        ([idea["text"], "Who can file my FBR return?"],),
    ).fetchall()
    assert stages == [("suggested", False), ("user", True)]
    # What was not chosen is offered again, and does not count.
    assert len(saved["ideas"]) == 46
    too_many = [q["text"] for q in [*saved["ideas"][:16]]]
    refused = api.put(f"{path}/prompts", json={"questions": too_many}, headers=headers)
    assert code(refused) == (402, "question_limit")


def test_setup_is_finished_after_the_first_measurement(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    headers = login(db)
    path = prepare(api, headers)
    refused = api.post(f"{path}/setup/finish", headers=headers)
    assert code(refused) == (409, "not_measured")
    api.post(f"{path}/measure", headers=headers).raise_for_status()
    assert api.get(path, headers=headers).json()["setup_finished"] is False
    for _ in range(2):  # Pressed twice.
        done = api.post(f"{path}/setup/finish", headers=headers)
        assert (done.status_code, done.json()["setup_finished"]) == (200, True)
    stranger = api.post(f"{path}/setup/finish", headers=login(db))
    assert code(stranger) == (404, "brand_not_found")
