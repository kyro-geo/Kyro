"""Pins and spot-checks (FR-2.12, FR-2.16): locked on Free, counted once per spot-check, never
scored, and refunded when nothing could be asked."""

from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
import psycopg
from conftest import Jobs
from fastapi.testclient import TestClient
from kyro_api.billing.plans import reconcile
from kyro_api.measure.run import current_week, queue_week
from seed import insert
from test_brands_api import code, login, prepare

Connection = psycopg.Connection[Any]


def on_starter(db: Connection, headers: dict[str, str]) -> None:
    """Puts the signed-in user on a Starter trial: 4 spot-checks a month."""
    now = datetime.now(UTC)
    user = jwt.decode(headers["Authorization"].split()[1], options={"verify_signature": False})[
        "sub"
    ]
    # On a fresh database the first brand of a domain starts its own trial (BR-51): replace it.
    db.execute("delete from subscriptions where user_id = %s", (user,))
    insert(
        db, "subscriptions", user_id=user, plan_id="starter", status="trialing",
        trial_end=now + timedelta(days=14), current_period_start=now,
        current_period_end=now + timedelta(days=30),
    )  # fmt: skip


def measured(api: TestClient, headers: dict[str, str], queue: Jobs) -> tuple[str, list[str]]:
    path = prepare(api, headers)
    assert api.post(f"{path}/measure", headers=headers).status_code == 202
    queue.sent.clear()
    ids = [q["id"] for q in api.get(f"{path}/prompts", headers=headers).json()["questions"]]
    return path, ids


def spot(api: TestClient, path: str, headers: dict[str, str], ids: list[str], key: str) -> Any:
    return api.post(
        f"{path}/spot-checks", json={"prompt_ids": ids, "idempotency_key": key}, headers=headers
    )


def used(db: Connection) -> int:
    (count,) = db.execute(
        "select count(*) from usage_events where metric = 'spot_checks_month' "
        "and released_at is null"
    ).fetchone()  # type: ignore[misc]
    return int(count)


def test_free_shows_the_lock(api: TestClient, db: Connection, queue: Jobs) -> None:
    headers = login(db)
    path, ids = measured(api, headers, queue)
    response = api.put(f"{path}/prompts/{ids[0]}/pin", json={"pinned": True}, headers=headers)
    assert code(response) == (402, "plan_required")
    assert response.json()["detail"]["required_plan"] == "starter"
    assert code(spot(api, path, headers, ids[:1], "free-key-1")) == (402, "plan_required")
    assert queue.sent == []


def test_a_spot_check_asks_the_pinned_questions_on_every_engine(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    headers = login(db)
    on_starter(db, headers)
    path, ids = measured(api, headers, queue)
    assert code(spot(api, path, headers, ids[:2], "not-pinned")) == (409, "not_pinned")
    for prompt in ids[:2]:
        pin = api.put(f"{path}/prompts/{prompt}/pin", json={"pinned": True}, headers=headers)
        assert pin.status_code == 204
    pinned = [q["pinned"] for q in api.get(f"{path}/prompts", headers=headers).json()["questions"]]
    assert pinned[:3] == [True, True, False]

    response = spot(api, path, headers, ids[:2], "first-check")
    assert response.status_code == 202, response.text
    check = response.json()
    # Starter's engines with a key here: ChatGPT and Gemini (Perplexity has none).
    assert sorted(check["engines"]) == ["chatgpt", "gemini"]
    assert len(check["results"]) == 4
    assert {r["status"] for r in check["results"]} == {"queued"}
    assert len(queue.sent) == 4

    # A retry with the same key returns the same spot-check, asks nothing and counts once.
    again = spot(api, path, headers, ids[:2], "first-check").json()
    assert again["id"] == check["id"]
    assert (len(queue.sent), used(db)) == (4, 1)

    # Never in the weekly results or the score.
    weekly = api.get(f"{path}/results", headers=headers).json()
    assert len(weekly) == 30  # 15 questions on 2 engines.
    listed = api.get(f"{path}/spot-checks", headers=headers).json()
    assert [c["id"] for c in listed] == [check["id"]]

    # Four a month on Starter; the fifth names the plan with more.
    for n in range(3):
        assert spot(api, path, headers, ids[:1], f"more-checks-{n}").status_code == 202
    response = spot(api, path, headers, ids[:1], "one-too-many")
    assert code(response) == (402, "limit_reached")
    assert response.json()["detail"]["required_plan"] == "pro"


def test_nothing_asked_is_not_counted(api: TestClient, db: Connection, queue: Jobs) -> None:
    headers = login(db)
    on_starter(db, headers)
    path, ids = measured(api, headers, queue)
    api.put(f"{path}/prompts/{ids[0]}/pin", json={"pinned": True}, headers=headers)
    queue.down = True
    check = spot(api, path, headers, ids[:1], "queue-is-down").json()
    assert {(r["status"], r["error_code"]) for r in check["results"]} == {
        ("failed", "queue_unavailable")
    }
    assert used(db) == 0


def test_only_the_owner_can_pin_or_check(api: TestClient, db: Connection, queue: Jobs) -> None:
    owner = login(db)
    on_starter(db, owner)
    path, ids = measured(api, owner, queue)
    stranger = login(db)
    on_starter(db, stranger)
    response = api.put(f"{path}/prompts/{ids[0]}/pin", json={"pinned": True}, headers=stranger)
    assert code(response) == (404, "brand_not_found")
    assert code(spot(api, path, stranger, ids[:1], "stranger-key")) == (404, "brand_not_found")
    assert api.get(f"{path}/spot-checks", headers=stranger).status_code == 404


def test_a_key_is_for_one_set_of_questions(api: TestClient, db: Connection, queue: Jobs) -> None:
    headers = login(db)
    on_starter(db, headers)
    path, ids = measured(api, headers, queue)
    for prompt in ids[:2]:
        api.put(f"{path}/prompts/{prompt}/pin", json={"pinned": True}, headers=headers)
    assert spot(api, path, headers, ids[:1], "one-key-here").status_code == 202
    assert code(spot(api, path, headers, ids[:2], "one-key-here")) == (409, "key_reused")
    # A paused question cannot be checked.
    db.execute(
        "update prompts set status = 'paused', pause_reason = 'plan_limit' where id = %s",
        (ids[1],),
    )
    assert code(spot(api, path, headers, ids[1:2], "paused-key")) == (409, "not_pinned")
    assert used(db) == 1


# Test new query (FR-2.12, D-118) ------------------------------------------------------------------


def ask_new(api: TestClient, path: str, headers: dict[str, str], text: str, key: str) -> Any:
    return api.post(
        f"{path}/prompts/test", json={"text": text, "idempotency_key": key}, headers=headers
    )


def test_a_new_query_is_asked_now_and_scored_from_next_week(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    headers = login(db)
    on_starter(db, headers)
    path, _ = measured(api, headers, queue)
    brand = path.rsplit("/", 1)[1]
    db.execute(
        "update prompts set status = 'removed' where id in (select id from prompts "
        "where brand_id = %s limit 1)", (brand,)
    )  # fmt: skip
    text = "How much does a root canal cost in Lahore?"
    made = ask_new(api, path, headers, text, "test-key-1")
    assert made.status_code == 202, made.text
    assert made.json()["tracked"] is True
    results = made.json()["spot_check"]["results"]
    assert {r["question"] for r in results} == {text} and len(queue.sent) == len(results) > 0
    assert used(db) == 1
    row = db.execute(
        "select id, funnel_stage, status, weekly_from from prompts where text = %s", (text,)
    ).fetchone()
    assert row is not None and row[1:3] == ("decision", "active")
    week = current_week(db, brand)  # type: ignore[arg-type]
    assert row[3] == week + timedelta(days=7)
    # Never among this week's scored runs, not by the schedule and not by "ask again".
    api.post(f"{path}/measure", headers=headers).raise_for_status()
    queue_week(db, brand, "chatgpt", week)  # type: ignore[arg-type]
    scored = "select count(*) from probe_runs where prompt_id = %s and spot_check_id is null"
    assert db.execute(scored, (row[0],)).fetchone() == (0,)
    queue_week(db, brand, "chatgpt", week + timedelta(days=7))  # type: ignore[arg-type]
    assert db.execute(scored, (row[0],)).fetchone() == (1,)
    listed = api.get(f"{path}/prompts", headers=headers).json()["questions"]
    assert [q["counts_from"] for q in listed if q["text"] == text] == [str(row[3])]
    # A retry counts once; the same question again, or the key for another text, is refused.
    queue.sent.clear()
    again = ask_new(api, path, headers, text, "test-key-1")
    assert again.status_code == 202, again.text
    assert again.json()["spot_check"]["id"] == made.json()["spot_check"]["id"]
    assert (queue.sent, used(db)) == ([], 1)
    assert code(ask_new(api, path, headers, "Another text?", "test-key-1")) == (
        409, "key_reused",
    )  # fmt: skip
    assert code(ask_new(api, path, headers, text.upper(), "test-key-2")) == (
        409, "question_exists",
    )  # fmt: skip


def test_a_new_query_without_room_is_asked_once_and_paused(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    headers = login(db)
    on_starter(db, headers)
    path, ids = measured(api, headers, queue)
    assert len(ids) == 15  # Starter is full.
    made = ask_new(api, path, headers, "Who treats gum disease in Lahore?", "full-key-1")
    assert (made.status_code, made.json()["tracked"]) == (202, False)
    states = [q["status"] for q in api.get(f"{path}/prompts", headers=headers).json()["questions"]]
    assert (states.count("active"), states.count("paused")) == (15, 1)
    for n in range(3):  # Starter's other three spot-checks.
        assert ask_new(api, path, headers, f"Question {n}?", f"more-key-{n}").status_code == 202
    assert ask_new(api, path, headers, "One more?", "more-key-9").status_code == 402


def test_a_new_query_is_locked_on_free_and_private(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    headers = login(db)
    path, _ = measured(api, headers, queue)
    assert code(ask_new(api, path, headers, "Is it open?", "free-key-1")) == (
        402, "plan_required",
    )  # fmt: skip
    assert queue.sent == []
    other = ask_new(api, path, login(db), "Is it open?", "other-key-1")
    assert code(other) == (404, "brand_not_found")


def test_a_new_query_that_cannot_be_sent_is_taken_back(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    headers = login(db)
    on_starter(db, headers)
    path, _ = measured(api, headers, queue)
    queue.down = True
    failed = ask_new(api, path, headers, "Is it open on Sunday?", "down-key-1")
    assert code(failed) == (503, "queue_unavailable")
    assert used(db) == 0
    queue.down = False
    again = ask_new(api, path, headers, "Is it open on Sunday?", "down-key-1")
    assert (again.status_code, again.json()["tracked"], used(db)) == (202, False, 1)
    assert len(queue.sent) == len(again.json()["spot_check"]["results"]) > 0
    # Room on a bigger plan in the middle of the week: it still starts in a full week.
    brand = path.rsplit("/", 1)[1]
    db.execute("update prompts set weekly_from = current_date - 30 where brand_id = %s "
               "and weekly_from is not null", (brand,))  # fmt: skip
    db.execute("update prompts set status = 'removed' where id in (select id from prompts "
               "where brand_id = %s and status = 'active' limit 1)", (brand,))  # fmt: skip
    owner = db.execute("select user_id from brands where id = %s", (brand,)).fetchone()
    assert owner is not None and reconcile(db, owner[0]).resumed == 1
    begins = db.execute("select weekly_from from prompts where brand_id = %s "
                        "and weekly_from is not null", (brand,)).fetchone()  # fmt: skip
    assert begins == (current_week(db, brand) + timedelta(days=7),)  # type: ignore[arg-type]
