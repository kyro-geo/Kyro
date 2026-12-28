"""The Reddit panel from stored citations only (FR-7.3, FR-7.7, FR-7.8, FT-72, FT-88, FT-89,
BR-16, BR-34, BR-39). The answers are made up; no Reddit request is made anywhere."""

from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
from conftest import Jobs
from fastapi.testclient import TestClient
from test_brands_api import code, login, prepare
from test_offsite import BEFORE, LAST, answer, question
from test_spot_checks import on_starter

Connection = psycopg.Connection[Any]
THREAD = "https://www.reddit.com/r/lahore/comments/abc123/best_accountant_in_lahore/"
OTHER = "https://old.reddit.com/r/pakistan/comments/xyz789/tax_filing_help"
KEY = "/r/lahore/comments/abc123/best_accountant_in_lahore"


def reddit_fixture(db: Connection, brand: str) -> None:
    q = [question(db, brand, f"accountant question {i}") for i in range(4)]
    recent = datetime.now(UTC) - timedelta(days=1)
    answer(db, brand, q[0], urls=(THREAD,), answered_at=recent, titles=("Best accountant?",))
    # A fixed age: a day of last week is less than 7 days ago when the test runs on a Monday.
    old = datetime.now(UTC) - timedelta(days=8)
    answer(db, brand, q[1], urls=(THREAD, OTHER), engine="perplexity", answered_at=old)
    answer(db, brand, q[2], urls=(THREAD,), own=True)
    answer(db, brand, q[3], urls=("https://www.icap.org.pk/firms",))
    # Cited the week before too: one more point for the first thread only.
    answer(db, brand, q[0], urls=(THREAD,), week=BEFORE)


def ready(api: TestClient, db: Connection) -> tuple[str, dict[str, str]]:
    headers = login(db)
    on_starter(db, headers)
    path = prepare(api, headers)
    reddit_fixture(db, path.rsplit("/", 1)[1])
    return path, headers


def test_threads_and_scores_trace_to_stored_citations(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    """FT-72, FT-88: score from the five rules; communities only from cited threads."""
    headers = login(db)
    on_starter(db, headers)
    path = prepare(api, headers)
    empty = api.get(f"{path}/offsite/reddit", headers=headers).json()
    assert (empty["threads"], empty["subreddits"], empty["week"]) == ([], [], None)
    reddit_fixture(db, path.rsplit("/", 1)[1])

    panel = api.get(f"{path}/offsite/reddit", headers=headers).json()
    assert panel["week"] == LAST.isoformat() and panel["tracked_answers"] == 4
    first, second = panel["threads"]
    assert first["key"] == KEY and first["title"] == "Best accountant?"
    assert first["points"] == [True, True, True, True, True] and first["score"] == 5
    assert first["evidence"] == "cited in 3 of 4 answers across 2 engines"
    assert first["brand_mentioned"] is True and first["status"] == "open"
    assert second["subreddit"] == "r/pakistan" and second["score"] == 1
    assert second["points"] == [False, False, False, True, False]
    assert [(s["name"], s["citations"], s["threads"]) for s in panel["subreddits"]] == [
        ("r/lahore", 3, 1),
        ("r/pakistan", 1, 1),
    ]
    other = login(db)
    assert api.get(f"{path}/offsite/reddit", headers=other).status_code == 404


def test_mark_as_posted_records_the_owners_link(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    """FT-89: the owner marks it; Kyro stores the link and never opens it or posts."""
    path, headers = ready(api, db)
    url = f"{path}/offsite/reddit/status"
    bad = api.put(url, json={"thread": KEY, "status": "in_progress",
                             "comment_url": "https://example.com/x"}, headers=headers)  # fmt: skip
    assert bad.status_code == 422
    comment = THREAD + "comment/def456/"
    posted = api.put(url, json={"thread": KEY, "status": "in_progress", "comment_url": comment},
                     headers=headers).json()  # fmt: skip
    assert (posted["status"], posted["comment_url"]) == ("in_progress", comment)
    task = db.execute(
        "select id, source, status, priority, dedupe_key from tasks where module = 'off_site'"
    ).fetchone()
    assert task is not None
    assert task[1:] == ("reddit_thread", "in_progress", "high", f"offsite:reddit:{KEY}")
    panel = api.get(f"{path}/offsite/reddit", headers=headers).json()
    assert panel["threads"][0]["comment_url"] == comment
    done = api.put(url, json={"thread": KEY, "status": "done"}, headers=headers).json()
    assert (done["status"], done["comment_url"]) == ("done", comment)
    db.execute("update tasks set status = 'verified' where id = %s", (task[0],))
    assert code(api.put(url, json={"thread": KEY, "status": "open"}, headers=headers)) == (
        409,
        "already_verified",
    )
    # A link to a comment on another thread is refused.
    wrong = {"thread": KEY, "status": "done", "comment_url": OTHER + "/comment/x/"}
    elsewhere = api.put(url, json=wrong, headers=headers)
    assert elsewhere.status_code == 422
    missing = api.put(url, json={"thread": "/r/x/comments/nope/none", "status": "done"},
                      headers=headers)  # fmt: skip
    assert code(missing) == (404, "thread_not_found")


def test_a_status_can_change_after_the_thread_stops_being_cited(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    path, headers = ready(api, db)
    url = f"{path}/offsite/reddit/status"
    assert api.put(url, json={"thread": KEY, "status": "in_progress"}, headers=headers).is_success
    db.execute("delete from citations where brand_id = %s", (path.rsplit("/", 1)[1],))
    undone = api.put(url, json={"thread": KEY, "status": "open"}, headers=headers)
    assert undone.status_code == 200, undone.text
    row = undone.json()
    assert (row["status"], row["score"], row["subreddit"]) == ("open", 0, "r/lahore")
    assert row["evidence"] == "not cited in the latest week"
