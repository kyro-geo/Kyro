"""Off-Site summary, weekly changes and Verified by the system only (FR-7.5, FR-7.9, FT-90,
BR-34, BR-44). The answers are made up."""

from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
from conftest import Jobs
from fastapi.testclient import TestClient
from kyro_api.offsite import progress
from test_brands_api import login, prepare
from test_offsite import DIRECTORY, LAST, answer, gap_fixture, on_free, question
from test_spot_checks import on_starter

Connection = psycopg.Connection[Any]
GAP = "icap-directory.example"


def ready(api: TestClient, db: Connection) -> tuple[str, dict[str, str], str]:
    headers = login(db)
    on_starter(db, headers)
    path = prepare(api, headers)
    brand = path.rsplit("/", 1)[1]
    gap_fixture(db, brand)
    return path, headers, brand


def test_the_summary_moves_when_an_action_is_marked(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    """FR-7.5: Done raises the share at once; undoing it lowers it."""
    path, headers, _ = ready(api, db)
    summary = api.get(f"{path}/offsite/summary", headers=headers).json()
    assert (summary["gaps_open"], summary["threads_cited"]) == (3, 0)
    assert (summary["actions"], summary["percent_done"]) == (4, 0)  # 3 gaps + 1 review site.
    status = f"{path}/offsite/gaps/{GAP}/status"
    assert api.put(status, json={"status": "done"}, headers=headers).is_success
    after = api.get(f"{path}/offsite/summary", headers=headers).json()
    assert (after["gaps_open"], after["done_or_verified"], after["percent_done"]) == (2, 1, 25)
    assert api.put(status, json={"status": "open"}, headers=headers).is_success
    undone = api.get(f"{path}/offsite/summary", headers=headers).json()
    assert undone["percent_done"] == 0


def test_free_counts_only_the_rows_it_shows(api: TestClient, db: Connection, queue: Jobs) -> None:
    """Hidden rows cannot be marked, so counting them would keep the share below 100%."""
    path, headers, brand = ready(api, db)
    q = question(db, brand, "where do people ask")
    threads = [f"https://www.reddit.com/r/pakistan/comments/abc{n}/t_{n}/" for n in range(5)]
    answer(db, brand, q, urls=tuple(threads))
    paid = api.get(f"{path}/offsite/summary", headers=headers).json()
    on_free(db, headers)
    free = api.get(f"{path}/offsite/summary", headers=headers).json()
    assert (paid["threads_cited"], free["threads_cited"]) == (5, 3)
    assert free["actions"] == paid["actions"] - 2


def test_weekly_changes_from_stored_answers(api: TestClient, db: Connection, queue: Jobs) -> None:
    """FT-90: with one week, the section waits; with two, new and lost match the sets."""
    headers = login(db)
    on_starter(db, headers)
    path = prepare(api, headers)
    brand = path.rsplit("/", 1)[1]
    q = question(db, brand, "accountant question")
    answer(db, brand, q, urls=(DIRECTORY,))
    one = api.get(f"{path}/offsite/changes", headers=headers).json()
    assert (one["previous_week"], one["new"], one["lost"]) == (None, [], [])
    answer(db, brand, q, urls=("https://www.brecorder.com/news/x",), week=LAST - timedelta(weeks=1))
    two = api.get(f"{path}/offsite/changes", headers=headers).json()
    assert [c["key"] for c in two["new"]] == [GAP]
    assert [c["key"] for c in two["lost"]] == ["brecorder.com"]


def test_only_a_later_answer_naming_the_brand_verifies(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    """BR-34: Done becomes Verified when the source is cited with the brand after it was Done."""
    path, headers, brand = ready(api, db)
    assert api.put(f"{path}/offsite/gaps/{GAP}/status", json={"status": "done"},
                   headers=headers).is_success  # fmt: skip
    assert progress.verify(db, brand) == 0  # No answer since.
    q = question(db, brand, "accountant question later")
    answer(db, brand, q, urls=(DIRECTORY,), own=True,
           answered_at=datetime.now(UTC) + timedelta(minutes=1))  # fmt: skip
    assert brand in [str(b) for b in progress.to_verify(db)]
    assert progress.verify(db, brand) == 1
    row = db.execute(
        "select t.status, e.actor from tasks t join task_events e on e.task_id = t.id "
        "where t.dedupe_key = %s order by e.created_at desc limit 1",
        (f"offsite:gap:{GAP}",),
    ).fetchone()
    assert row == ("verified", "system")
    assert progress.verify(db, brand) == 0  # Once.
