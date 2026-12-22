"""Improve Pages, stages 1 to 4, on a real database (FR-4.1, FR-4.10, Algorithms 8, 9 and 12,
FT-25, FT-61, FT-82, BR-32, BR-34). Pages, vectors and answers are made up."""

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import numpy as np
import psycopg
from fastapi.testclient import TestClient
from kyro_api.improve.store import diagnose_brand, measured_since_diagnosis
from psycopg.types.json import Jsonb
from seed import insert
from test_brands_api import code, login, prepare
from test_spot_checks import on_starter

Connection = psycopg.Connection[Any]
DIM = 384
LONG = " ".join(["word"] * 320)


def axis(i: int) -> list[float]:
    vector = np.zeros(DIM)
    vector[i] = 1.0
    return vector.tolist()


class Embed:
    """Each question text names the axis of its vector: "question 3" is axis 3."""

    def __call__(self, texts: Sequence[str]) -> list[list[float]]:
        return [axis(int(text.rsplit(" ", 1)[1])) for text in texts]


def site(db: Connection, brand: str, *, javascript: bool = False) -> tuple[UUID, list[UUID]]:
    """A crawl with three pages: audit (axis 0), payroll (axis 1) and a page that needs
    JavaScript when asked."""
    crawl = insert(db, "crawls", brand_id=brand, trigger="setup", page_limit=10,
                   status="succeeded", finished_at=datetime.now(UTC))  # fmt: skip
    pages = []
    for i, (slug, flags) in enumerate((
        ("audit", {}), ("payroll", {}), ("app", {"needs_javascript": javascript}),
    )):  # fmt: skip
        page = insert(db, "pages", brand_id=brand, last_crawl_id=crawl, depth=i,
                      url=f"https://shop.example.com/{slug}", title=slug.title(),
                      text="We do audits for many companies. " + LONG)  # fmt: skip
        insert(db, "page_diagnostics", brand_id=brand, page_id=page, crawl_id=crawl,
               http_status=200, word_count=322, flags=Jsonb(flags))  # fmt: skip
        insert(db, "passages", brand_id=brand, page_id=page, stable_id="p1",
               heading_path=[slug.title()], text="Hi.", content_hash=slug,
               embedding=str(axis(i)))  # fmt: skip
        pages.append(page)
    return crawl, pages


def answered(db: Connection, brand: str, question: str, *, named: bool) -> tuple[UUID, UUID]:
    now = datetime.now(UTC)
    prompt = insert(db, "prompts", brand_id=brand, text=question, normalized_text=question,
                    is_branded=False, source="user", status="active", activated_at=now)  # fmt: skip
    run = insert(db, "probe_runs", brand_id=brand, prompt_id=prompt, engine="chatgpt",
                 week=now.date() - timedelta(days=now.weekday()), status="succeeded",
                 model_id="example-1", answered_at=now, answer_text="Rival is good.")  # fmt: skip
    db.execute(
        "insert into competitors (brand_id, domain, name) values (%s, %s, 'Rival') "
        "on conflict do nothing",
        (brand, "rival.example"),
    )
    rival = db.execute("select id from competitors where brand_id = %s", (brand,)).fetchone()
    assert rival is not None
    rival_id = rival[0]
    insert(db, "mentions", brand_id=brand, run_id=run, name="Rival", competitor_id=rival_id,
           rank=1)  # fmt: skip
    if named:
        insert(db, "mentions", brand_id=brand, run_id=run, name="Shop", is_own=True, rank=2)
    return prompt, run


def setup(api: TestClient, db: Connection) -> tuple[str, dict[str, str], str]:
    headers = login(db)
    path = prepare(api, headers)
    return path, headers, path.rsplit("/", 1)[1]


def tasks(db: Connection, brand: str) -> dict[str, tuple[str, str, str]]:
    return {
        key: (kind, priority, status)
        for key, kind, priority, status in db.execute(
            "select dedupe_key, kind, priority, status from tasks where brand_id = %s", (brand,)
        )
    }


def test_free_sees_the_diagnosis_with_zero_credits(api: TestClient, db: Connection) -> None:
    """FT-82 and FT-25: a Free account sees every flag and the technical fix list; nothing is
    reserved or charged."""
    path, headers, brand = setup(api, db)
    empty = api.get(f"{path}/diagnostics", headers=headers).json()
    assert (empty["state"], empty["pages"]) == ("not_crawled", [])
    _, pages = site(db, brand, javascript=True)
    assert diagnose_brand(db, UUID(brand), Embed) == 1
    body = api.get(f"{path}/diagnostics", headers=headers).json()
    assert body["state"] == "diagnosed" and body["pages_read"] == 2
    app = next(p for p in body["pages"] if p["id"] == str(pages[2]))
    assert not app["readable"] and app["priority"] == "high" and app["open_tasks"] == 1
    flagged = {c["id"] for c in app["checks"] if not c["passed"]}
    assert {"javascript", "answer_first", "wording", "specifics"} <= flagged
    listed = api.get(f"{path}/opt-tasks", headers=headers).json()
    assert [(t["kind"], t["priority"]) for t in listed] == [("technical", "high")]
    user = db.execute("select user_id from brands where id = %s", (brand,)).fetchone()
    assert db.execute(
        "select count(*) from credit_reservations where user_id = %s", user
    ).fetchone() == (0,)


def test_lost_questions_become_content_tasks(api: TestClient, db: Connection) -> None:
    """Algorithm 9: a lost question that a page covers is a task on that page, with the
    competitor named instead; one that no page covers goes to Blog Writer; a question the
    answers named the brand for makes no task."""
    path, headers, brand = setup(api, db)
    _, pages = site(db, brand)
    audit, _ = answered(db, brand, "question 0", named=False)
    answered(db, brand, "question 1", named=True)
    uncovered, _ = answered(db, brand, "question 9", named=False)
    diagnose_brand(db, UUID(brand), Embed)
    found = tasks(db, brand)
    assert found[f"page:{pages[0]}"] == ("structural", "high", "open")
    assert f"page:{pages[1]}" not in found
    assert found[f"prompt:{uncovered}"][0] == "content_gap"
    why = db.execute("select why from tasks where dedupe_key = %s", (f"page:{pages[0]}",))
    assert "Named instead: Rival" in why.fetchone()[0][0]  # type: ignore[index]
    coverage = dict(db.execute(
        "select prompt_id, lost from prompt_coverage where brand_id = %s", (brand,)
    ).fetchall())  # fmt: skip
    assert coverage[audit] is True and len(coverage) == 3
    assert measured_since_diagnosis(db) == [] or UUID(brand) not in measured_since_diagnosis(db)
    del headers, path


def test_a_fixed_flag_closes_its_technical_task(api: TestClient, db: Connection) -> None:
    """BR-34: Done when the re-crawl sees the fix live; the event says the system did it."""
    _, _, brand = setup(api, db)
    crawl, pages = site(db, brand, javascript=True)
    diagnose_brand(db, UUID(brand), Embed)
    key = f"fix:{pages[2]}:javascript"
    assert tasks(db, brand)[key][2] == "open"
    db.execute("update page_diagnostics set flags = '{}' where crawl_id = %s", (crawl,))
    diagnose_brand(db, UUID(brand), Embed)
    assert tasks(db, brand)[key][2] == "done"
    event = db.execute(
        "select e.actor, e.detail from task_events e join tasks t on t.id = e.task_id "
        "where t.dedupe_key = %s",
        (key,),
    ).fetchone()
    assert event == ("system", {"reason": "fixed_on_recrawl"})


def test_incoming_links_open_the_right_task(api: TestClient, db: Connection) -> None:
    """FT-61: a contradicted claim is High; a lost question opens its page or Blog Writer; a
    failed Website Scan check is a technical fix; Fix first reopens its task. Nothing says
    "+N pts"."""
    path, headers, brand = setup(api, db)
    _, pages = site(db, brand)
    covered, run = answered(db, brand, "question 1", named=False)
    uncovered, _ = answered(db, brand, "question 9", named=False)
    passage = db.execute("select id from passages where page_id = %s", (pages[1],)).fetchone()
    claim = insert(db, "claims", brand_id=brand, run_id=run, claim_text="Closed on Sundays",
                   type="hours", verdict="contradicted", evidence_passage_id=passage[0],  # type: ignore[index]
                   evidence_quote="Open on Sundays", judged_at=datetime.now(UTC))  # fmt: skip
    route = f"{path}/improve/route"

    before = api.post(route, json={"source": "prompt", "id": str(covered)}, headers=headers)
    assert code(before) == (409, "not_diagnosed")
    diagnose_brand(db, UUID(brand), Embed)

    claimed = api.post(route, json={"source": "claim", "id": str(claim)}, headers=headers).json()
    assert claimed["module"] == "improve_pages" and claimed["target"].startswith("/improve?task=")
    row = db.execute("select priority, status, page_id from tasks where id = %s",
                     (claimed["task_id"],)).fetchone()  # fmt: skip
    assert row == ("high", "in_progress", pages[1])

    lost = api.post(route, json={"source": "prompt", "id": str(covered)}, headers=headers).json()
    assert lost["module"] == "improve_pages"
    gap = api.post(route, json={"source": "prompt", "id": str(uncovered)}, headers=headers).json()
    assert gap["module"] == "blog_writer" and "topic=question%209" in gap["target"]

    insert(db, "readiness_reports", brand_id=brand, crawl_id=db.execute(
        "select id from crawls where brand_id = %s and status = 'succeeded'", (brand,)
    ).fetchone()[0], score=40, band="foundation", rubric_version="t", checks=Jsonb([  # type: ignore[index]
        {"id": "llms_txt", "label": "llms.txt", "points": 0, "max_points": 1,
         "detail": "No llms.txt was found.", "category": "access"},
        {"id": "headings", "label": "Clear headings", "points": 5, "max_points": 5,
         "detail": "ok", "category": "content"},
    ]))  # fmt: skip
    scan = api.post(route, json={"source": "scan", "id": "llms_txt"}, headers=headers).json()
    assert scan["module"] == "improve_pages"
    passed = api.post(route, json={"source": "scan", "id": "headings"}, headers=headers)
    assert code(passed) == (409, "check_passed")

    first = api.get(f"{path}/fix-first", headers=headers).json()
    assert len(first) == 3 and first[0]["priority"] == "high"
    again = api.post(route, json={"source": "fix_first", "id": first[0]["id"]}, headers=headers)
    assert again.json()["task_id"] == first[0]["id"]
    texts = " ".join(" ".join([t["title"], *t["why"]]) for t in first)
    assert "pts" not in texts


def test_another_account_cannot_route_or_read(api: TestClient, db: Connection) -> None:
    path, headers, brand = setup(api, db)
    site(db, brand)
    other = login(db)
    on_starter(db, other)
    assert api.get(f"{path}/diagnostics", headers=other).status_code == 404
    assert api.get(f"{path}/opt-tasks", headers=other).status_code == 404
    response = api.post(f"{path}/improve/route", json={"source": "scan", "id": "x"}, headers=other)
    assert response.status_code == 404
    del headers


def test_heading_and_entity_suggestions_on_free(api: TestClient, db: Connection) -> None:  # FT-37
    path, headers, brand = setup(api, db)
    _, pages = site(db, brand)
    db.execute("update pages set headings = '[]' where id = %s", (pages[0],))
    found = api.get(f"{path}/pages/{pages[0]}/structure", headers=headers)
    assert found.status_code == 200, found.text
    body = found.json()
    assert body["outline"] and body["outline"][0]["level"] == 1 and body["current"] == []
    assert " is a" in body["entity"] or " is an" in body["entity"]
    other_path, other_headers, _ = setup(api, db)
    assert api.get(f"{other_path}/pages/{pages[0]}/structure",
                   headers=other_headers).status_code == 404  # fmt: skip
