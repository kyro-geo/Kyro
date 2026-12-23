"""Off-Site from stored answers (FR-7.1, FR-7.5, FT-21, BR-29, BR-34, D-090). The answers are
made up; every row must trace back to their citations."""

from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID

import jwt
import psycopg
from conftest import Jobs
from fastapi.testclient import TestClient
from seed import insert
from test_brands_api import code, login, prepare
from test_spot_checks import on_starter

Connection = psycopg.Connection[Any]
TODAY = datetime.now(UTC).date()
LAST = TODAY - timedelta(days=TODAY.weekday() + 7)
BEFORE = LAST - timedelta(weeks=1)


def user_of(headers: dict[str, str]) -> str:
    sub = jwt.decode(headers["Authorization"].split()[1], options={"verify_signature": False})
    return str(sub["sub"])


def on_free(db: Connection, headers: dict[str, str]) -> None:
    db.execute("delete from subscriptions where user_id = %s", (user_of(headers),))


def question(db: Connection, brand: str, text: str) -> UUID:
    return insert(
        db, "prompts", brand_id=brand, text=text, normalized_text=text, is_branded=False,
        source="user", status="active", activated_at="2026-11-01",
    )  # fmt: skip


def answer(
    db: Connection,
    brand: str,
    prompt: UUID,
    *,
    urls: tuple[str, ...] = (),
    own: bool = False,
    others: tuple[str, ...] = ("Lahore Tax Advisors",),
    engine: str = "chatgpt",
    week: date = LAST,
    answered_at: datetime | None = None,
    titles: tuple[str | None, ...] = (),
) -> UUID:
    db.execute("update engines set enabled = true where id = %s", (engine,))
    run = insert(
        db, "probe_runs", brand_id=brand, prompt_id=prompt, engine=engine, week=week,
        run_no=1, status="succeeded", model_id=f"{engine}-model", answer_text="An answer",
        raw=psycopg.types.json.Jsonb({}), answered_at=answered_at or week + timedelta(days=1),
        parsed_at=week + timedelta(days=1), parser_version="v1",
    )  # fmt: skip
    if own:
        insert(db, "mentions", brand_id=brand, run_id=run, name="Example Dental", is_own=True)
    for rank, name in enumerate(others, 1):
        insert(db, "mentions", brand_id=brand, run_id=run, name=name, rank=rank)
    for position, url in enumerate(urls, 1):
        title = titles[position - 1] if position <= len(titles) else None
        domain = url.split("/")[2].removeprefix("www.")
        insert(db, "citations", brand_id=brand, run_id=run, position=position, url=url,
               title=title, domain=domain, is_own=domain == "shop.example.com")  # fmt: skip
    return run


DIRECTORY = "https://icap-directory.example/firms/lahore"
VIDEOS = ("https://www.youtube.com/watch?v=a", "https://www.youtube.com/watch?v=b")


def gap_fixture(db: Connection, brand: str) -> None:
    q = [question(db, brand, f"accountant question {i}") for i in range(5)]
    answer(db, brand, q[0], urls=(DIRECTORY, "https://www.brecorder.com/news/x"),
           titles=("ICAP firm directory",))  # fmt: skip
    answer(db, brand, q[1], urls=(DIRECTORY,), engine="perplexity")
    answer(db, brand, q[2], urls=(DIRECTORY, VIDEOS[0]), others=("Al-Rehman Financial",))
    answer(db, brand, q[3], urls=(VIDEOS[1], "https://shop.example.com/about"), own=True)
    answer(db, brand, q[4], urls=("https://www.trustpilot.com/review/lta",))
    # Last week's answers are not this week's gaps.
    answer(db, brand, q[4], urls=("https://www.yelp.com/biz/old",), week=BEFORE)


def test_gaps_trace_to_stored_citations(api: TestClient, db: Connection, queue: Jobs) -> None:
    """FT-21: rows from citation data; the status moves when the owner marks it."""
    headers = login(db)
    on_starter(db, headers)
    path = prepare(api, headers)
    empty = api.get(f"{path}/offsite/gaps", headers=headers).json()
    assert (empty["rows"], empty["week"], empty["data_as_of"]) == ([], None, None)
    gap_fixture(db, path.rsplit("/", 1)[1])

    found = api.get(f"{path}/offsite/gaps", headers=headers).json()
    assert found["week"] == LAST.isoformat() and found["tracked_answers"] == 5
    rows = {r["source"]: r for r in found["rows"]}
    # YouTube is cited in an answer that names the brand, so it is not a gap.
    assert list(rows) == ["icap-directory.example", "brecorder.com", "trustpilot.com"]
    top = rows["icap-directory.example"]
    assert (top["kind"], top["priority"], top["prompts_affected"]) == ("directory", "high", 3)
    assert top["engines"] == ["chatgpt", "perplexity"]
    assert top["cited_for"] == ["Lahore Tax Advisors", "Al-Rehman Financial"]
    assert (top["example_url"], top["example_title"]) == (DIRECTORY, "ICAP firm directory")
    assert (top["status"], top["task_id"], found["more_locked"]) == ("open", None, 0)

    url = f"{path}/offsite/gaps/icap-directory.example/status"
    moved = api.put(url, json={"status": "in_progress"}, headers=headers)
    assert moved.status_code == 200 and moved.json()["status"] == "in_progress"
    again = api.put(url, json={"status": "in_progress"}, headers=headers).json()
    assert again["task_id"] == moved.json()["task_id"]  # Once, not twice.
    assert api.put(url, json={"status": "done"}, headers=headers).json()["status"] == "done"
    task = db.execute(
        "select module, source, title, priority, why from tasks where id = %s",
        (moved.json()["task_id"],),
    ).fetchone()
    assert task is not None and task[:4] == (
        "off_site", "citation_gap", "Get listed on icap-directory.example", "high",
    )  # fmt: skip
    assert "3 of your tracked questions" in task[4][0]
    events = db.execute(
        "select from_status, to_status, actor from task_events where task_id = %s "
        "order by created_at", (moved.json()["task_id"],),
    ).fetchall()  # fmt: skip
    assert events == [("open", "in_progress", "user"), ("in_progress", "done", "user")]
    assert code(api.put(f"{path}/offsite/gaps/yelp.com/status", json={"status": "done"},
                        headers=headers)) == (404, "gap_not_found")  # fmt: skip
    assert api.put(url, json={"status": "verified"}, headers=headers).status_code == 422


def test_a_source_that_stops_being_a_gap_stays_listed(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    headers = login(db)
    on_starter(db, headers)
    path = prepare(api, headers)
    brand = path.rsplit("/", 1)[1]
    gap_fixture(db, brand)
    url = f"{path}/offsite/gaps/trustpilot.com/status"
    assert api.put(url, json={"status": "done"}, headers=headers).status_code == 200
    # The brand is now named where Trustpilot is cited: it is no longer a gap.
    answer(db, brand, question(db, brand, "new q"), own=True,
           urls=("https://www.trustpilot.com/review/zafar",))  # fmt: skip
    rows = {r["source"]: r for r in api.get(f"{path}/offsite/gaps", headers=headers).json()["rows"]}
    past = rows["trustpilot.com"]
    assert (past["current"], past["status"], past["kind"]) == (False, "done", None)
    assert past["example_url"] == "https://www.trustpilot.com/review/lta"
    assert api.put(url, json={"status": "open"}, headers=headers).json()["status"] == "open"


def test_free_sees_the_top_three(api: TestClient, db: Connection, queue: Jobs) -> None:
    headers = login(db)
    path = prepare(api, headers)
    on_free(db, headers)
    brand = path.rsplit("/", 1)[1]
    gap_fixture(db, brand)
    answer(db, brand, question(db, brand, "q extra"), urls=("https://www.yelp.com/biz/lta",))
    found = api.get(f"{path}/offsite/gaps", headers=headers).json()
    assert [r["source"] for r in found["rows"]] == [
        "icap-directory.example", "brecorder.com", "trustpilot.com",
    ]  # fmt: skip
    assert (found["shown_limit"], found["more_locked"], found["required_plan"]) == (
        3, 1, "starter",
    )  # fmt: skip
    hidden = api.put(f"{path}/offsite/gaps/yelp.com/status", json={"status": "done"},
                     headers=headers)  # fmt: skip
    assert code(hidden) == (404, "gap_not_found")


def test_only_the_owner_sees_gaps(api: TestClient, db: Connection, queue: Jobs) -> None:
    headers = login(db)
    path = prepare(api, headers)
    other = login(db)
    assert api.get(f"{path}/offsite/gaps", headers=other).status_code == 404
    assert api.get(f"{path}/offsite/gaps").status_code == 401
