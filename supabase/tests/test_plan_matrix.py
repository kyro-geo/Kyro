"""Every lock and limit of the plan table, asked of the API on each plan (FR-10.2, FR-10.14,
FT-107, FT-114). The table is what the pricing page promises (SRS Table 3.3). A feature that a plan
lacks answers 402 with the plan that has it; on a plan that has it, no answer is a 402."""

from typing import Any
from uuid import uuid4

import psycopg
import pytest
from conftest import Jobs
from fastapi.testclient import TestClient
from kyro_api import entitlements
from test_account_api import subscribe, user_of
from test_brands_api import code, login, prepare

Connection = psycopg.Connection[Any]
PLANS = ["free", "starter", "pro", "agency"]
ID = str(uuid4())
KEY = {"idempotency_key": ID}

# What, the request, and the first plan that has it.
LOCKS: list[tuple[str, str, str, dict[str, Any] | None, str]] = [
    ("question review", "PUT", "/prompts", {"questions": ["Who fixes teeth?"]}, "starter"),
    ("Google data", "GET", "/google/summary", None, "starter"),
    ("Google connection", "POST", "/google/connect", None, "starter"),
    ("GitHub connection", "POST", "/github/connect", None, "starter"),
    ("pin a question", "PUT", f"/prompts/{ID}/pin", {"pinned": True}, "starter"),
    ("spot-check", "POST", "/spot-checks", KEY | {"prompt_ids": [ID]}, "starter"),
    ("test a new query", "POST", "/prompts/test", KEY | {"text": "Who fixes teeth?"}, "starter"),
    ("share of voice", "GET", "/sov", None, "starter"),
    ("where they win", "GET", "/where-they-win", None, "starter"),
    ("topic gaps", "GET", "/topic-gaps", None, "starter"),
    ("refresh", "POST", "/competitors/refresh", KEY | {"section": "topic_gaps"}, "starter"),
    ("keyword tables", "GET", "/keywords", None, "starter"),
    ("new competitor pages", "GET", "/new-competitor-pages", None, "pro"),
    ("add a fact", "POST", "/evidence", {"text": "Open since 2004."}, "starter"),
    ("rewrite", "POST", f"/opt-tasks/{ID}/generate", KEY, "starter"),
    ("JSON-LD", "POST", f"/pages/{ID}/jsonld", {"type": "Organization"}, "starter"),
    ("export a fix", "GET", f"/change-sets/{ID}/export", None, "starter"),
    ("fix pull request", "POST", f"/change-sets/{ID}/pull-request", {"path": "a.html"}, "starter"),
    ("results", "GET", "/change-results", None, "starter"),
    ("write an article", "POST", "/blog/drafts", {"title": "Fees"}, "starter"),
    ("copy an article", "POST", f"/blog/drafts/{ID}/copy", None, "starter"),
    ("article pull request", "POST", f"/blog/drafts/{ID}/pull-request", {}, "starter"),
    ("Page Builder export", "GET", f"/page-builder/batches/{ID}/export", None, "pro"),
    ("Page Builder writing", "POST", f"/page-builder/batches/{ID}/generate", KEY, "pro"),
    (
        "Off-Site draft",
        "POST",
        "/offsite/drafts",
        {"section": "gap", "target": "a.example"},
        "starter",
    ),
    ("report", "GET", "/report", None, "starter"),
]


@pytest.mark.parametrize("plan", PLANS)
def test_a_locked_feature_names_its_plan_and_an_open_one_is_never_refused(
    api: TestClient, db: Connection, queue: Jobs, plan: str
) -> None:
    headers = login(db)
    if plan != "free":
        subscribe(db, user_of(headers), plan)
    path = prepare(api, headers)
    wrong = []
    for name, method, route, body, first in LOCKS:
        reply = api.request(method, path + route, json=body, headers=headers)
        locked = PLANS.index(plan) < PLANS.index(first)
        needs = reply.json()["detail"]["required_plan"] if reply.status_code == 402 else None
        # 405 or 422, or a 404 without our own code, would be a mistake in this table.
        ours = reply.status_code < 400 or isinstance(reply.json().get("detail"), dict)
        if not ours or (needs != first if locked else reply.status_code == 402):
            wrong.append(f"{name}: {reply.status_code} {reply.text[:90]}")
    assert not wrong, "\n".join(wrong)


@pytest.mark.parametrize(
    ("plan", "questions", "rivals", "pages", "engines", "bigger"),
    [
        ("free", 10, 0, 10, ["gemini"], "starter"),
        ("starter", 15, 2, 50, ["chatgpt", "gemini", "perplexity"], "pro"),
        ("pro", 40, 5, 100, ["chatgpt", "gemini", "perplexity", "claude"], None),
        ("agency", 75, 5, 100, ["chatgpt", "gemini", "perplexity", "claude"], None),
    ],
)
def test_each_plan_stops_at_its_own_limits(
    api: TestClient, db: Connection, queue: Jobs, plan: str, questions: int, rivals: int,
    pages: int, engines: list[str], bigger: str | None,
) -> None:  # fmt: skip
    headers = login(db)
    user = user_of(headers)
    if plan != "free":
        subscribe(db, user, plan)
    path = prepare(api, headers)
    assert list(entitlements.load(db, user).engines) == engines
    crawl = db.execute("select page_limit from crawls where brand_id = %s", (path[12:],))
    assert crawl.fetchone() == (pages,)
    if plan != "free":
        many = [f"Question number {n} about dentists" for n in range(questions + 1)]
        refused = api.put(f"{path}/prompts", json={"questions": many}, headers=headers)
        assert code(refused) == (402, "question_limit")
        saved = api.put(f"{path}/prompts", json={"questions": many[:-1]}, headers=headers)
        assert saved.status_code == 200
    listed = api.get(f"{path}/prompts", headers=headers).json()
    assert (listed["limit"], listed["can_edit"]) == (questions, plan != "free")
    for n in range(rivals + 1):
        reply = api.post(
            f"{path}/competitors",
            json={"name": f"Rival Number {n}", "url": f"rival-{n}.example.com"},
            headers=headers,
        )
        if n < rivals:
            assert reply.status_code == 201, reply.text
    assert reply.status_code in (402, 429)
    if bigger:
        assert reply.json()["detail"]["required_plan"] == bigger


def test_a_brand_starts_no_plan_without_a_payment(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    """D-138: adding a website leaves the account on Free, with its locks."""
    headers = login(db)
    prepare(api, headers)
    rights = api.get("/api/account/entitlements", headers=headers).json()
    assert (rights["plan"]["id"], rights["source"]) == ("free", "free")
