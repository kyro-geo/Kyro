"""Applied detection, confirmation and the Measure tab (FR-4.9, FR-4.13, BR-27, BR-34, API-36,
D-066). Probe answers are seeded; nothing is called."""

from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
from fastapi.testclient import TestClient
from kyro_api.improve.live import detect, is_live
from seed import insert
from test_export import accepted_job
from test_generation import GOOD, forget_calls, settings  # noqa: F401  (fixtures)

Connection = psycopg.Connection[Any]


def test_is_live() -> None:
    page = "<p>A return costs from Rs 5,000 and is filed  within 3 days.</p>"
    assert is_live(page, [("Our fees are fair.", "A return costs from Rs 5,000 and is filed "
                                                 "within 3 days.")])  # fmt: skip
    assert not is_live(page, [("x", "Something else.")])
    assert is_live(page, [("Our fees are fair.", "")]) and not is_live(page, [("Rs 5,000", "")])
    assert not is_live(page, [])


def runs(db: Connection, brand: str, week: Any, answers: int, mentioned: int) -> None:
    prompt = db.execute("select id from prompts where brand_id = %s and text = 'question 0'",
                        (brand,)).fetchone()  # fmt: skip
    assert prompt is not None
    for i in range(answers):
        engine = ["chatgpt", "gemini", "perplexity", "claude"][i % 4]
        run = insert(db, "probe_runs", brand_id=brand, prompt_id=prompt[0], engine=engine,
                     week=week, run_no=1 + i // 4, status="succeeded", model_id="example-1",
                     answered_at=datetime.now(UTC), parsed_at=datetime.now(UTC), parser_version="t",
                     answer_text="An answer.")  # fmt: skip
        if i < mentioned:
            insert(db, "mentions", brand_id=brand, run_id=run, name="Shop", is_own=True, rank=1)


def test_detected_confirmed_and_measured(api: TestClient, db: Connection) -> None:
    path, headers, job = accepted_job(api, db)
    brand = path.rsplit("/", 1)[1]
    change = api.post(f"{path}/opt-jobs/{job}/change-set", headers=headers).json()
    assert detect(db, brand) == 0  # Not exported yet.
    api.post(f"{path}/change-sets/{change['id']}/copied", headers=headers)
    assert detect(db, brand) == 0  # Exported, but not on the page.
    early = api.post(f"{path}/change-sets/{change['id']}/confirm-applied", headers=headers)
    assert early.status_code == 409
    measured = api.get(f"{path}/change-sets/{change['id']}/measure", headers=headers).json()
    assert measured["state"] == "not_live" and "question 0" in measured["questions"]

    db.execute("update pages set text = %s where id = (select page_id from change_sets "
               "where id = %s)", (f"<p>{GOOD['proposed']}</p>", change["id"]))  # fmt: skip
    assert detect(db, brand) == 1 and detect(db, brand) == 0
    waiting = api.get(f"{path}/change-sets/{change['id']}/measure", headers=headers).json()
    assert waiting["state"] == "waiting" and "Waiting" in waiting["note"]

    today = datetime.now(UTC).date()
    this_week = today - timedelta(days=today.weekday())
    live_week = this_week - timedelta(weeks=3)
    db.execute("delete from mentions where run_id in (select id from probe_runs "
               "where brand_id = %s)", (brand,))  # fmt: skip
    db.execute("delete from probe_runs where brand_id = %s", (brand,))
    db.execute("update change_sets set detected_live_at = %s where id = %s",
               (datetime.combine(live_week, datetime.min.time(), UTC) + timedelta(days=2),
                change["id"]))  # fmt: skip
    for back in (1, 2, 3, 4):
        runs(db, brand, live_week - timedelta(weeks=back), 4, 1)
    for ahead in (1, 2):
        runs(db, brand, live_week + timedelta(weeks=ahead), 4, 4)
    seen = api.get(f"{path}/change-sets/{change['id']}/measure", headers=headers).json()
    assert seen["state"] == "higher_after" and seen["weeks_after"] == 2
    assert "not proof of cause" in seen["note"] and "caused" not in seen["note"]
    assert seen["before"]["answers"] == 16 and seen["after"]["mentioned"] == 8
    assert seen["search_console"]["connected"] is False
    assert seen["verdict"] is None  # The weekly job has not stored a verdict yet.
    ended = this_week - timedelta(weeks=1)
    insert(db, "verdicts", brand_id=brand, change_set_id=change["id"], week=ended,
           snapshots=2, tests=1, evidence="before_after", verdict="too_early",
           reason="few_snapshots", changed_questions=1, changed_before_k=4, changed_before_n=16,
           changed_after_k=8, changed_after_n=8, level=0.95, engines=["chatgpt"],
           model_changed=False, method="t")  # fmt: skip
    stored = api.get(f"{path}/change-sets/{change['id']}/measure", headers=headers).json()
    assert stored["verdict"] == "too_early"
    assert stored["verdict_week"] == str(ended)

    db.execute("delete from mentions where run_id in (select id from probe_runs where brand_id = "
               "%s and week > %s)", (brand, live_week))  # fmt: skip
    for ahead in (1, 2):
        db.execute("insert into mentions (brand_id, run_id, name, is_own, rank) select brand_id, "
                   "id, 'Shop', true, 1 from probe_runs where brand_id = %s and week = %s "
                   "limit 1", (brand, live_week + timedelta(weeks=ahead)))  # fmt: skip
    same = api.get(f"{path}/change-sets/{change['id']}/measure", headers=headers).json()
    assert same["state"] == "no_visible_change"

    listed = api.get(f"{path}/opt-tasks", headers=headers).json()
    assert any(t["job_id"] == job and t["change_set_id"] == change["id"] for t in listed)
    done = api.post(f"{path}/change-sets/{change['id']}/confirm-applied", headers=headers)
    assert done.status_code == 200 and done.json()["status"] == "done"
    status = db.execute("select status from tasks where id = %s", (done.json()["task_id"],))
    assert status.fetchone() == ("done",)


def test_another_brand_cannot_measure(api: TestClient, db: Connection) -> None:
    path, headers, job = accepted_job(api, db)
    change = api.post(f"{path}/opt-jobs/{job}/change-set", headers=headers).json()["id"]
    other_path, other_headers, _ = accepted_job(api, db)
    assert api.get(f"{other_path}/change-sets/{change}/measure",
                   headers=other_headers).status_code == 404  # fmt: skip


def test_an_edit_on_a_changed_page_is_stale(api: TestClient, db: Connection) -> None:
    path, headers, job = accepted_job(api, db)
    fresh = api.get(f"{path}/opt-jobs/{job}", headers=headers).json()["edits"]
    assert fresh and not any(edit["stale"] for edit in fresh)
    db.execute("update passages set text = text || ' Changed.' where id = %s",
               (fresh[0]["passage_id"],))  # fmt: skip
    stale = api.get(f"{path}/opt-jobs/{job}", headers=headers).json()["edits"]
    assert stale[0]["stale"] is True


def test_search_console_before_and_after(api: TestClient, db: Connection) -> None:  # FT-63
    path, headers, job = accepted_job(api, db)
    brand = path.rsplit("/", 1)[1]
    change = api.post(f"{path}/opt-jobs/{job}/change-set", headers=headers).json()
    today = datetime.now(UTC).date()
    live = datetime.combine(today - timedelta(days=10), datetime.min.time(), UTC)
    db.execute("update change_sets set detected_live_at = %s where id = %s", (live, change["id"]))
    url = db.execute("select p.url from change_sets c join pages p on p.id = c.page_id "
                     "where c.id = %s", (change["id"],)).fetchone()  # fmt: skip
    assert url is not None
    insert(db, "google_connections", brand_id=brand, provider="gsc", property="sc-domain:x",
           status="active", imported_through=today - timedelta(days=2))  # fmt: skip
    for back, clicks, shown in ((5, 2, 40), (20, 3, 60), (40, 50, 900), (-3, 9, 120)):
        insert(db, "gsc_metrics", brand_id=brand, date=live.date() - timedelta(days=back),
               page=url[0], query="dentist", clicks=clicks, impressions=shown)  # fmt: skip
    gsc = api.get(f"{path}/change-sets/{change['id']}/measure", headers=headers).json()
    gsc = gsc["search_console"]
    assert gsc["connected"] and gsc["data_as_of"] == str(today - timedelta(days=2))
    # 28 days before the live date (day 40 is outside); up to 28 after, as far as imported.
    assert (gsc["clicks_before"], gsc["impressions_before"]) == (5, 100)
    assert (gsc["clicks_after"], gsc["impressions_after"]) == (9, 120)
    assert gsc["days_before"] == 28 and gsc["days_after"] == 8
