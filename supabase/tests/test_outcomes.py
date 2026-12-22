"""Weekly held-out verdicts and the Results API (FR-8.8, BR-34, BR-36, FT-91, FT-92, D-072).

The answers are fixture 1 of `docs/results_hand_calculation.md`, stored as probe runs, so the
verdict that the weekly job stores must equal the hand calculation. Nothing is called."""

from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID

import psycopg
from fastapi.testclient import TestClient
from kyro_api.held_out import assign
from kyro_api.measure.run import current_week
from kyro_api.outcomes import _set_status, compute_week, due, results
from seed import insert
from test_export import accepted_job
from test_generation import forget_calls, settings  # noqa: F401  (fixtures)
from test_held_out import brand_with_pages, change

Connection = psycopg.Connection[Any]
# Named answers per question: four weeks before, then three weeks after (fixture 1).
CHANGED = [([0, 0, 0, 0], [1, 1, 1]), ([1, 0, 0, 0], [1, 1, 1]), ([0, 0, 0, 0], [1, 0, 1])]
HELD = [([0, 0, 0, 0], [0, 0, 0]), ([0, 1, 0, 0], [0, 1, 0]), ([1, 0, 1, 0], [1, 0, 0]),
        ([0, 0, 0, 0], [0, 0, 0])]  # fmt: skip


def answer(db: Connection, brand: UUID, prompt: UUID, week: date, named: int) -> None:
    run = insert(db, "probe_runs", brand_id=brand, prompt_id=prompt, engine="chatgpt",
                 week=week, run_no=1, status="succeeded", model_id="example-1",
                 answered_at=datetime.now(UTC), parsed_at=datetime.now(UTC), parser_version="t",
                 answer_text="An answer.")  # fmt: skip
    if named:
        insert(db, "mentions", brand_id=brand, run_id=run, name="Shop", is_own=True, rank=1)


def fixture(db: Connection, weeks_after: int = 3) -> tuple[UUID, list[UUID], UUID, date]:
    """Fixture 1, live `weeks_after + 1` weeks ago, so its last after-week has just ended."""
    brand, pages, prompts = brand_with_pages(db, [3, 4])
    live_week = current_week(db, brand) - timedelta(weeks=weeks_after + 1)
    made = change(db, brand, pages[0], export_kind="copy",
                  exported_at=datetime.combine(live_week, datetime.min.time(), UTC))  # fmt: skip
    assert assign(db, brand, made) == 1
    db.execute("update change_sets set detected_live_at = %s where id = %s",
               (datetime.combine(live_week, datetime.min.time(), UTC) + timedelta(days=2),
                made))  # fmt: skip
    for ids, answers in ((prompts[0], CHANGED), (prompts[1], HELD)):
        for prompt, (before, after) in zip(ids, answers, strict=True):
            for back, named in enumerate(before):
                answer(db, brand, prompt, live_week - timedelta(weeks=4 - back), named)
            for ahead, named in enumerate(after[:weeks_after]):
                answer(db, brand, prompt, live_week + timedelta(weeks=ahead + 1), named)
            answer(db, brand, prompt, live_week, 1)  # The live week itself is never counted.
    return brand, pages, made, live_week + timedelta(weeks=weeks_after)


def stored(db: Connection, made: UUID) -> dict[str, Any]:
    with db.cursor(row_factory=psycopg.rows.dict_row) as cursor:
        row = cursor.execute("select * from verdicts where change_set_id = %s "
                             "order by week desc limit 1", (made,)).fetchone()  # fmt: skip
    assert row is not None
    return row


def test_the_stored_verdict_is_the_hand_calculation(db: Connection) -> None:
    """Fixture 1: Helped, band 0.44214 to 1.21064 (FT-91 through the weekly job)."""
    brand, _, made, week = fixture(db)
    assert compute_week(db, brand, week) == 1
    row = stored(db, made)
    assert row["verdict"] == "helped" and row["evidence"] == "held_out" and row["snapshots"] == 3
    assert (row["changed_before_k"], row["changed_before_n"]) == (1, 12)
    assert (row["changed_after_k"], row["changed_after_n"]) == (8, 9)
    assert (row["held_before_k"], row["held_before_n"], row["held_after_k"],
            row["held_after_n"]) == (3, 16, 2, 12)  # fmt: skip
    assert abs(row["ci_low"] - 0.44214) < 5e-4 and abs(row["ci_high"] - 1.21064) < 5e-4
    assert row["engines"] == ["chatgpt"]
    assert compute_week(db, brand, week) == 1  # Again: replaced, not added.
    assert db.execute("select count(*) from verdicts where change_set_id = %s",
                      (made,)).fetchone() == (1,)  # fmt: skip


def test_two_snapshots_are_too_early(db: Connection) -> None:
    """FT-92 through the weekly job."""
    brand, _, made, week = fixture(db, weeks_after=2)
    compute_week(db, brand, week)
    row = stored(db, made)
    assert row["verdict"] == "too_early" and row["snapshots"] == 2 and row["ci_low"] is None


def test_a_model_change_is_marked(db: Connection) -> None:
    brand, _, made, week = fixture(db)
    marker = (week - timedelta(days=7), "example-1", "example-x")
    db.execute("delete from model_markers where engine = 'chatgpt'")
    compute_week(db, brand, week)
    assert stored(db, made)["model_changed"] is False
    db.execute("insert into model_markers (engine, changed_on, from_model, to_model) "
               "values ('chatgpt', %s, %s, %s)", marker)  # fmt: skip
    try:
        compute_week(db, brand, week)
        assert stored(db, made)["model_changed"] is True
    finally:
        db.execute("delete from model_markers where engine = 'chatgpt' and changed_on = %s "
                   "and to_model = %s", (marker[0], marker[2]))  # fmt: skip


def exported(week: date) -> dict[str, object]:
    return {"export_kind": "copy", "exported_at": datetime.combine(week, datetime.min.time(), UTC)}


def test_a_held_out_page_changed_later_stops_counting(db: Connection) -> None:
    """Its only held-out page changed: before and after only, still measured (not Too early)."""
    brand, pages, made, week = fixture(db)
    change(db, brand, pages[1], **exported(week))
    compute_week(db, brand, week)
    row = stored(db, made)
    assert row["evidence"] == "before_after" and row["snapshots"] == 3
    assert row["verdict"] in ("higher_after", "lower_after", "no_visible_change")
    assert row["held_questions"] is None


def test_a_draft_on_a_held_out_page_changes_nothing(db: Connection) -> None:
    """Only an exported change makes a page "changed"; a draft never left Kyro."""
    brand, pages, made, week = fixture(db)
    change(db, brand, pages[1])
    compute_week(db, brand, week)
    assert stored(db, made)["verdict"] == "helped"


def test_held_out_pages_changed_later_are_not_listed(db: Connection) -> None:
    """The screen names only the unchanged pages the verdict really compares with."""
    brand, pages, made, week = fixture(db)
    listed = next(c for c in results(db, brand).changes if c.change_set_id == made)
    assert len(listed.held_out_pages) == 1
    compute_week(db, brand, week)
    change(db, brand, pages[1], **exported(week + timedelta(weeks=1)))
    listed = next(c for c in results(db, brand).changes if c.change_set_id == made)
    assert len(listed.held_out_pages) == 1  # Changed after the week its verdict counts.
    change(db, brand, pages[1], **exported(week))
    listed = next(c for c in results(db, brand).changes if c.change_set_id == made)
    assert listed.held_out_pages == []


def test_a_later_change_to_the_same_page_ends_the_test(db: Connection) -> None:
    brand, pages, made, week = fixture(db)
    later = insert(db, "change_sets", brand_id=brand, page_id=pages[0], export_kind="copy",
                   exported_at=datetime.combine(week, datetime.min.time(), UTC))  # fmt: skip
    assert later
    compute_week(db, brand, week)
    assert stored(db, made)["snapshots"] == 2  # The week of the new change is not counted.


def test_a_later_change_before_three_snapshots_ends_the_test_early(db: Connection) -> None:
    brand, pages, made, week = fixture(db)
    change(db, brand, pages[0], **exported(week - timedelta(weeks=1)))
    compute_week(db, brand, week)
    row = stored(db, made)
    assert row["verdict"] == "too_early" and row["reason"] == "ended_early"
    assert row["snapshots"] == 1


def test_a_later_draft_does_not_end_the_test(db: Connection) -> None:
    brand, pages, made, week = fixture(db)
    change(db, brand, pages[0])
    compute_week(db, brand, week)
    assert stored(db, made)["snapshots"] == 3


def test_before_weeks_end_at_the_export(db: Connection) -> None:
    """Exported a week before Kyro saw it live: that week may already show the change."""
    brand, _, made, week = fixture(db)
    db.execute("update change_sets set exported_at = exported_at - interval '7 days' "
               "where id = %s", (made,))  # fmt: skip
    compute_week(db, brand, week)
    row = stored(db, made)
    assert (row["changed_before_k"], row["changed_before_n"]) == (1, 9)


def test_due_skips_weeks_outside_the_test(db: Connection) -> None:
    """Live in the last ended week, or more than 8 weeks ago: no row is due, so no hourly loop."""
    brand, _, made, week = fixture(db, weeks_after=0)
    assert (brand, week) not in due(db)
    db.execute("update change_sets set detected_live_at = detected_live_at - interval '9 weeks' "
               "where id = %s", (made,))  # fmt: skip
    assert (brand, week) not in due(db)


def test_due_lists_the_last_ended_week_once(db: Connection) -> None:
    brand, _, _, week = fixture(db)
    assert (brand, week) in due(db)
    compute_week(db, brand, week)
    assert (brand, week) not in due(db)


def test_verified_follows_the_latest_verdict(api: TestClient, db: Connection) -> None:
    """BR-34: Verified only from Done, and back to Done when no longer Helped."""
    path, headers, job = accepted_job(api, db)
    brand = UUID(path.rsplit("/", 1)[1])
    made = UUID(api.post(f"{path}/opt-jobs/{job}/change-set", headers=headers).json()["id"])
    task = db.execute("select task_id from opt_jobs where id = %s", (job,)).fetchone()
    assert task is not None
    db.execute("update tasks set status = 'in_progress' where id = %s", (task[0],))
    _set_status(db, brand, made, True)
    assert db.execute("select status from tasks where id = %s", task).fetchone() == ("in_progress",)
    db.execute("update tasks set status = 'done' where id = %s", (task[0],))
    _set_status(db, brand, made, True)
    assert db.execute("select status from tasks where id = %s", task).fetchone() == ("verified",)
    _set_status(db, brand, made, False)
    assert db.execute("select status from tasks where id = %s", task).fetchone() == ("done",)


def test_results_lists_exported_changes(api: TestClient, db: Connection) -> None:
    path, headers, job = accepted_job(api, db)
    made = api.post(f"{path}/opt-jobs/{job}/change-set", headers=headers).json()["id"]
    empty = api.get(f"{path}/change-results", headers=headers)
    assert empty.status_code == 200 and empty.json()["changes"] == []
    api.post(f"{path}/change-sets/{made}/copied", headers=headers)
    body = api.get(f"{path}/change-results", headers=headers).json()
    assert [c["verdict"] for c in body["changes"]] == ["not_live"]
    assert body["counts"] == {"not_live": 1} and body["changes"][0]["net"] is None
    db.execute("update change_sets set detected_live_at = now() where id = %s", (made,))
    live = api.get(f"{path}/change-results", headers=headers).json()["changes"][0]
    assert live["verdict"] == "too_early" and live["snapshots"] == 0
    assert live["weeks_since_live"] == 0


def test_results_are_locked_on_free(api: TestClient, db: Connection) -> None:
    path, headers, _ = accepted_job(api, db)
    db.execute("delete from subscriptions where user_id = (select user_id from brands "
               "where id = %s)", (path.rsplit("/", 1)[1],))  # fmt: skip
    locked = api.get(f"{path}/change-results", headers=headers)
    assert locked.status_code == 402 and "starter" in locked.text.lower()


def test_another_user_cannot_read_results(api: TestClient, db: Connection) -> None:
    path, _, _ = accepted_job(api, db)
    _, other_headers, _ = accepted_job(api, db)
    assert api.get(f"{path}/change-results", headers=other_headers).status_code == 404
