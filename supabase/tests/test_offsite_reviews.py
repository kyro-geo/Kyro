"""Reviews from cited review pages (FR-7.2, FT-42, BR-15, BR-34, BR-38, BR-39). The answers are
made up; every platform must trace back to a cited review page."""

from typing import Any

import psycopg
from conftest import Jobs
from fastapi.testclient import TestClient
from seed import insert
from test_brands_api import code, login, prepare
from test_offsite import BEFORE, answer, question
from test_spot_checks import on_starter

Connection = psycopg.Connection[Any]
FACT = "We handle statutory audit and tax filing for companies across Lahore."


def reviews_fixture(db: Connection, brand: str) -> None:
    q = [question(db, brand, f"accountant question {i}") for i in range(3)]
    answer(db, brand, q[0], urls=("https://g.page/r/lta", "https://www.dawn.com/news/1"))
    answer(db, brand, q[1], urls=("https://maps.google.com/?cid=1",), engine="perplexity")
    answer(db, brand, q[2], urls=("https://www.trustpilot.com/review/x",), own=True)
    answer(db, brand, q[0], urls=("https://www.yelp.com/biz/old",), week=BEFORE)
    insert(db, "evidence_items", brand_id=brand, source="user", text=FACT)


def ready(api: TestClient, db: Connection) -> tuple[str, dict[str, str]]:
    headers = login(db)
    on_starter(db, headers)
    path = prepare(api, headers)
    reviews_fixture(db, path.rsplit("/", 1)[1])
    return path, headers


def test_platforms_trace_to_cited_review_pages(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    """FT-42: the platform list comes from cited review pages of the latest week."""
    headers = login(db)
    on_starter(db, headers)
    path = prepare(api, headers)
    empty = api.get(f"{path}/offsite/reviews", headers=headers).json()
    assert (empty["rows"], empty["week"]) == ([], None)
    reviews_fixture(db, path.rsplit("/", 1)[1])
    rows = api.get(f"{path}/offsite/reviews", headers=headers).json()["rows"]
    assert [(r["platform"], r["name"], r["why"], r["with_brand"]) for r in rows] == [
        ("google-business-profile", "Google Business Profile", "cited in 2 of 3 answers", 0),
        ("trustpilot.com", "Trustpilot", "cited in 1 of 3 answers", 1),
    ]
    assert all(r["status"] == "open" for r in rows)
    other = login(db)
    assert api.get(f"{path}/offsite/reviews", headers=other).status_code == 404


def test_the_owner_sets_the_status_and_only_a_measurement_verifies(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    path, headers = ready(api, db)
    url = f"{path}/offsite/reviews/google-business-profile/status"
    asked = api.put(url, json={"status": "in_progress"}, headers=headers).json()
    assert asked["status"] == "in_progress"
    task = db.execute(
        "select id, source, dedupe_key from tasks where module = 'off_site'"
    ).fetchone()
    assert task is not None and task[1:] == ("review", "offsite:review:google-business-profile")
    assert api.put(url, json={"status": "verified"}, headers=headers).status_code == 422
    db.execute("update tasks set status = 'verified' where id = %s", (task[0],))
    assert code(api.put(url, json={"status": "open"}, headers=headers)) == (409, "already_verified")
    missing = api.put(f"{path}/offsite/reviews/yelp.com/status", json={"status": "done"},
                      headers=headers)  # fmt: skip
    assert code(missing) == (404, "platform_not_found")


def test_a_review_request_is_drafted_with_no_send_and_counts_once(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    """FT-42: the chosen language, a review-link placeholder, no incentive, no send action."""
    path, headers = ready(api, db)
    url = f"{path}/offsite/drafts"
    target = {"section": "review", "target": "google-business-profile"}
    made = api.post(url, json=target | {"language": "ur-Latn"}, headers=headers)
    assert made.status_code == 201, made.text
    body = made.json()
    assert body["kind"] == "review_request" and body["language"] == "ur-Latn"
    assert "[ADD REVIEW LINK]" in body["body"] and "Google Business Profile" in body["body"]
    checks = {c["id"]: c["passed"] for c in body["checks"]}
    assert checks == {"facts": True, "claims": True, "placeholders": False, "incentive": True,
                      "honest": True}  # fmt: skip
    again = api.post(url, json=target | {"language": "ur-Latn"}, headers=headers)
    assert (again.status_code, again.json()["id"]) == (200, body["id"])
    used = db.execute(
        "select metric, sum(amount) from usage_events where released_at is null "
        "and metric like '%%draft%%' group by metric"
    ).fetchall()
    assert used == [("offsite_drafts_month", 1)]  # Not the Reddit pace.
    # The owner pastes the review link; an offer in return fails the check.
    filled = body["body"].replace("[ADD REVIEW LINK]", "https://g.page/r/lta/review")
    filled = filled.replace("[ADD CUSTOMER NAME]", "Ali")
    edited = api.put(f"{url}/{body['id']}", json={"body": filled}, headers=headers).json()
    assert edited["ready"] is True, edited["checks"]
    bribe = api.put(f"{url}/{body['id']}", json={"body": filled + "\nAapko 10% off milega."},
                    headers=headers).json()  # fmt: skip
    assert {c["id"]: c["passed"] for c in bribe["checks"]}["incentive"] is False
    assert code(api.post(url, json=target | {"paste": "some pasted text"}, headers=headers)) == (
        400,
        "not_supported",
    )
    missing = api.post(url, json={"section": "review", "target": "yelp.com"}, headers=headers)
    assert code(missing) == (404, "platform_not_found")
