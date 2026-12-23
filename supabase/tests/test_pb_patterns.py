"""The Page Builder patterns list on a real database (FR-6.1, FT-40, FT-68, D-101)."""

from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
from fastapi.testclient import TestClient
from seed import insert
from test_blog_output import on_pro
from test_blog_topics import setup
from test_brands_api import login
from test_generation import user_of
from test_spot_checks import on_starter

Connection = psycopg.Connection[Any]
CITIES = ("Lahore", "Karachi", "Islamabad", "Multan", "Quetta")


def add_prompts(db: Connection, brand: str, texts: list[str], **extra: Any) -> list[Any]:
    return [
        insert(db, "prompts", brand_id=brand, text=text, normalized_text=text.lower(),
               is_branded=False, source="user", **extra)
        for text in texts
    ]  # fmt: skip


def patterns(api: TestClient, path: str, headers: dict[str, str]) -> dict[str, Any]:
    found = api.get(f"{path}/page-builder/patterns", headers=headers)
    assert found.status_code == 200, found.text
    body: dict[str, Any] = found.json()
    return body


def named(body: dict[str, Any], name: str) -> dict[str, Any] | None:
    return next((p for p in body["patterns"] if p["name"] == name), None)


def test_starter_sees_patterns_but_cannot_build(api: TestClient, db: Connection) -> None:
    """FT-40, FT-68: three city prompts give a pattern; Starter may look, not build."""
    path, headers, brand = setup(api, db)
    on_starter(db, headers)
    add_prompts(db, brand, [f"Plumber in {city}" for city in CITIES[:3]])
    body = patterns(api, path, headers)
    found = named(body, "plumber in {city}")
    assert found is not None, body
    assert found["variables"] == ["city"] and found["location"]
    assert sorted(found["prompts"]) == ["Plumber in Islamabad", "Plumber in Karachi",
                                        "Plumber in Lahore"]  # fmt: skip
    assert (found["priority"], found["status"], found["task_id"]) == ("medium", "open", None)
    assert found["why"] == ["3 tracked questions follow this pattern."]
    assert body["can_build"] is False and body["single_location"] is False
    on_pro(db, user_of(db, brand))
    assert patterns(api, path, headers)["can_build"] is True


def test_removed_and_branded_prompts_do_not_count(api: TestClient, db: Connection) -> None:
    path, headers, brand = setup(api, db)
    add_prompts(db, brand, ["Plumber in Lahore", "Plumber in Karachi"])
    add_prompts(db, brand, ["Plumber in Multan"], status="removed")
    insert(db, "prompts", brand_id=brand, text="Plumber in Quetta", normalized_text="x",
           is_branded=True, source="user")  # fmt: skip
    assert named(patterns(api, path, headers), "plumber in {city}") is None


def test_measured_answers_set_a_high_priority(api: TestClient, db: Connection) -> None:
    """Five prompts and a low mention rate: High, with the evidence in "Why" (BR-35)."""
    path, headers, brand = setup(api, db)
    ids = add_prompts(db, brand, [f"Plumber in {city}" for city in CITIES])
    today = datetime.now(UTC).date()
    week = today - timedelta(days=today.weekday())
    for prompt in ids:
        insert(db, "probe_runs", brand_id=brand, prompt_id=prompt, engine="gemini", week=week,
               status="succeeded", answer_text="Try another plumber.", model_id="m",
               answered_at=week)  # fmt: skip
    found = named(patterns(api, path, headers), "plumber in {city}")
    assert found is not None and found["priority"] == "high"
    assert found["why"][1] == "You were named in 0 of 5 answers to them in the last 4 weeks."


def test_another_account_cannot_read_the_list(api: TestClient, db: Connection) -> None:
    path, _, brand = setup(api, db)
    add_prompts(db, brand, [f"Plumber in {city}" for city in CITIES[:3]])
    other = login(db)
    assert api.get(f"{path}/page-builder/patterns", headers=other).status_code == 404
