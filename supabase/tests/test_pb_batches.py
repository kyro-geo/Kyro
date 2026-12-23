"""Templates, the data step and the estimate on a real database (FR-6.2 to FR-6.5, BR-8, BR-41,
FT-20, FT-40, FT-41, FT-69, D-101). Nothing here reserves a credit."""

from typing import Any

import psycopg
from fastapi.testclient import TestClient
from kyro_api import credits
from kyro_api.entitlements import load
from test_blog_output import on_pro
from test_blog_topics import setup
from test_brands_api import code, login
from test_credits import left
from test_generation import user_of
from test_pb_patterns import CITIES, add_prompts
from test_spot_checks import on_starter

Connection = psycopg.Connection[Any]
KEY = "pattern:plumber in {}"
CSV = (
    "city,facts,serves_place,address\n"
    "Lahore,Office in Gulberg; Same-day visits,yes,12 Main Boulevard\n"
    "Karachi,Visits by arrangement; Weekend calls,yes,\n"
    "Karachi,Another fact,yes,\n"
    "Multan,,yes,\n"
)


def ready(api: TestClient, db: Connection, *, pro: bool = True) -> tuple[str, dict[str, str], Any]:
    path, headers, brand = setup(api, db)
    on_starter(db, headers)
    user = user_of(db, brand)
    if pro:
        on_pro(db, user)
        # The Pro allowance now, as the first paid request would grant it.
        credits.ensure_monthly_credits(db, load(db, user))
    add_prompts(db, brand, [f"Plumber in {city}" for city in CITIES[:3]])
    return path, headers, user


def template(api: TestClient, path: str, headers: dict[str, str]) -> dict[str, Any]:
    made = api.post(f"{path}/page-builder/templates", json={"pattern_key": KEY}, headers=headers)
    assert made.status_code == 201, made.text
    body: dict[str, Any] = made.json()
    return body


def test_starter_cannot_create_a_template(api: TestClient, db: Connection) -> None:
    """FT-68: Starter sees the patterns and gets 402 with the plan that allows building."""
    path, headers, _ = ready(api, db, pro=False)
    refused = api.post(f"{path}/page-builder/templates", json={"pattern_key": KEY},
                       headers=headers)  # fmt: skip
    assert code(refused) == (402, "plan_required")
    assert refused.json()["detail"]["required_plan"] == "pro"


def test_a_template_is_created_once_and_marks_the_pattern(api: TestClient, db: Connection) -> None:
    """FT-40: the template has the variable as a marked placeholder; the pattern becomes a
    shared task in progress (BR-34)."""
    path, headers, _ = ready(api, db)
    first = template(api, path, headers)
    assert first["body"]["title"] == "Plumber in {{ city }}"
    assert first["slug_pattern"] == "plumber-in-{city}" and first["status"] == "in_progress"
    assert first["columns"] == ["city", "facts", "serves_place", "address", "phone"]
    assert template(api, path, headers)["id"] == first["id"]
    listed = api.get(f"{path}/page-builder/patterns", headers=headers).json()["patterns"]
    mine = next(p for p in listed if p["key"] == KEY)
    assert (mine["status"], mine["template_id"]) == ("in_progress", first["id"])
    unknown = api.post(f"{path}/page-builder/templates", json={"pattern_key": "pattern:nothing"},
                       headers=headers)  # fmt: skip
    assert unknown.status_code == 404
    csv = api.get(f"{path}/page-builder/templates/{first['id']}/csv", headers=headers)
    assert csv.text == "city,facts,serves_place,address,phone\r\n"


def test_an_edit_that_drops_a_variable_is_refused(api: TestClient, db: Connection) -> None:
    path, headers, _ = ready(api, db)
    found = template(api, path, headers)
    url = f"{path}/page-builder/templates/{found['id']}"
    body = found["body"] | {"title": "Plumbers near you"}
    refused = api.put(url, json={"body": body, "slug_pattern": "plumber-in-{city}"},
                      headers=headers)  # fmt: skip
    assert code(refused) == (400, "variable_missing")
    sections = [{"heading": "How we work", "text": "We call back within the hour."}]
    edited = api.put(url, json={"body": found["body"] | {"sections": sections},
                                "slug_pattern": "plumbers-{city}", "hub_path": "/areas"},
                     headers=headers)  # fmt: skip
    assert edited.status_code == 200, edited.text
    assert edited.json()["slug_pattern"] == "plumbers-{city}"
    assert edited.json()["body"]["sections"] == sections


def test_rows_are_validated_with_no_credit_used(api: TestClient, db: Connection) -> None:
    """FT-69, FT-41: duplicates and thin rows are rejected before any credit; the estimate is
    2 credits a page from the credit costs, with the batch limit of the plan."""
    path, headers, user = ready(api, db)
    found = template(api, path, headers)
    before = left(db, user)
    made = api.post(f"{path}/page-builder/templates/{found['id']}/batches", json={"csv": CSV},
                    headers=headers)  # fmt: skip
    assert made.status_code == 201, made.text
    batch = made.json()
    assert [(r["validation"], r["reason"]) for r in batch["rows"]] == [
        ("ok", None), ("ok", None), ("duplicate", "Same as row 2"),
        ("rejected", "No unique data: add at least one real fact for this page"),
    ]  # fmt: skip
    estimate = batch["estimate"]
    assert (estimate["pages"], estimate["credits_per_page"], estimate["credits"]) == (2, 2, 4)
    assert (estimate["batch_limit"], estimate["within_limit"]) == (20, True)
    assert estimate["credits_left"] == left(db, user)
    assert left(db, user) == before
    again = api.get(f"{path}/page-builder/batches/{batch['id']}", headers=headers)
    assert again.json()["rows"] == batch["rows"]
    missing = api.post(f"{path}/page-builder/templates/{found['id']}/batches",
                       json={"csv": "city\nLahore\n"}, headers=headers)  # fmt: skip
    assert code(missing) == (400, "missing_columns")
    table = api.post(f"{path}/page-builder/templates/{found['id']}/batches",
                     json={"rows": [{"values": {"city": "Quetta"}, "facts": "A real fact",
                                     "serves_place": True}]}, headers=headers)  # fmt: skip
    assert table.status_code == 201 and table.json()["estimate"]["pages"] == 1


def test_over_the_batch_limit_the_estimate_says_so(api: TestClient, db: Connection) -> None:
    path, headers, _ = ready(api, db)
    found = template(api, path, headers)
    rows = [{"values": {"city": f"Town {i}"}, "facts": f"Fact {i}", "serves_place": True}
            for i in range(21)]  # fmt: skip
    batch = api.post(f"{path}/page-builder/templates/{found['id']}/batches", json={"rows": rows},
                     headers=headers).json()  # fmt: skip
    assert (batch["estimate"]["pages"], batch["estimate"]["within_limit"]) == (21, False)


def test_another_account_cannot_reach_a_template(api: TestClient, db: Connection) -> None:
    path, headers, _ = ready(api, db)
    found = template(api, path, headers)
    other = login(db)
    assert api.get(f"{path}/page-builder/templates/{found['id']}", headers=other).status_code == 404
