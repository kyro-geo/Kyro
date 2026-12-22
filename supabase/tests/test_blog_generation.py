"""Paid articles on a real database: reserve, write, check, charge, release (FR-5.2, BR-7, BR-12,
BR-25, BR-46, UC-11, FT-19, D-086). The writing model is a recorded reply in the documented
format; nothing is called."""

import json
import threading
from collections.abc import Iterator
from decimal import Decimal
from typing import Any
from uuid import UUID

import httpx2
import psycopg
import pytest
from fastapi.testclient import TestClient
from kyro_api import jobs
from kyro_api.blog.generation import _names, run
from kyro_api.improve.writer import Writer
from kyro_api.measure.spend import SpendGuard
from kyro_api.settings import Settings
from pydantic import SecretStr
from test_blog_topics import lost_topic, setup
from test_brands_api import code
from test_credits import left
from test_generation import user_of
from test_spot_checks import on_starter

Connection = psycopg.Connection[Any]
FACT = "Annual returns cost Rs 15,000 for salaried people."


def article(**changes: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "title": "What an annual return costs",
        "summary": FACT + " The fee depends on scope.",
        "sections": [
            {"heading": "What affects the fee", "paragraphs": [
                {"text": "The fee depends on your records.", "evidence": []},
                {"text": FACT, "evidence": []},
            ]},
            {"heading": "Results", "paragraphs": [
                {"text": "98% of our clients get a refund.", "evidence": []},
            ]},
        ],
        "faqs": [{"question": "Can I file myself?", "answer": "Yes, but check the scope first.",
                  "evidence": []}],
        "seo": {"meta_title": "Annual return fees", "meta_description": "What it costs.",
                "slug": "annual-return-fees", "focus_keyword": "annual return fees",
                "og_title": "Annual return fees", "og_description": "What it costs."},
    }  # fmt: skip
    body.update(changes)
    return body


@pytest.fixture(autouse=True)
def forget_calls(db: Connection) -> Iterator[None]:
    yield
    db.execute("delete from llm_calls where purpose in ('article', 'article_refresh')")


@pytest.fixture
def settings(settings: Settings) -> Settings:
    return settings.model_copy(update={"anthropic_api_key": SecretStr("not-a-real-key")})


def writer(reply: dict[str, Any] | None = None, *, status: int = 200) -> Writer:
    body = {
        "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-sonnet-5-5",
        "stop_reason": "end_turn",
        "content": [{"type": "text", "text": json.dumps(reply or article())}],
        "usage": {"input_tokens": 4_000, "output_tokens": 3_000},
    }  # fmt: skip
    answer = body if status == 200 else {"type": "error", "error": {"type": "api_error"}}
    transport = httpx2.MockTransport(lambda request: httpx2.Response(status, json=answer))
    return Writer("not-a-real-key", "claude-sonnet-5-5", transport=transport)


def work(db: Connection, job: str, found: Writer) -> str:
    guard = SpendGuard(db, total_cap=Decimal(100), user_cap=Decimal(100))
    return run(db, UUID(job), writer=found, guard=guard)


def ready(api: TestClient, db: Connection) -> tuple[str, dict[str, str], str, str, UUID]:
    path, headers, brand = setup(api, db)
    on_starter(db, headers)
    prompt, task = lost_topic(db, brand)
    del prompt
    return path, headers, brand, task, user_of(db, brand)


def generate(api: TestClient, path: str, task: str, headers: dict[str, str], **body: Any) -> Any:
    return api.post(
        f"{path}/blog/topics/{task}/generate",
        json={"idempotency_key": "key-0001", "facts_first": [FACT]} | body,
        headers=headers,
    )


def draft_of(db: Connection, task: str) -> dict[str, Any] | None:
    row = db.execute(
        "select id, title, body, version, mode, evidence_hash, passages from article_drafts "
        "where task_id = %s and discarded_at is null",
        (task,),
    ).fetchone()
    if row is None:
        return None
    return dict(zip(("id", "title", "body", "version", "mode", "hash", "passages"), row,
                    strict=True))  # fmt: skip


def test_an_article_is_reserved_once_and_charged_on_delivery(
    api: TestClient, db: Connection, queue: Any
) -> None:
    """FT-19: the price comes from the credit costs; a retry reserves nothing more; the draft,
    its first version and the charge are saved together; every figure traces to evidence."""
    path, headers, _, task, user = ready(api, db)
    before = left(db, user)
    first = generate(api, path, task, headers)
    assert first.status_code == 202, first.text
    job = first.json()
    assert (job["status"], job["credit_state"], job["credits"]) == ("queued", "reserved", 3)
    again = generate(api, path, task, headers)
    assert again.json()["id"] == job["id"]
    assert left(db, user) == before - 3  # Held once.
    assert [s for s in queue.sent if s[0] == jobs.GENERATE_ARTICLE] == [
        (jobs.GENERATE_ARTICLE, job["id"])
    ] * 2
    assert work(db, job["id"], writer()) == "succeeded"
    assert work(db, job["id"], writer()) == "succeeded"  # Run twice: nothing changes.
    state = api.get(f"{path}/blog/jobs/{job['id']}", headers=headers).json()
    assert state["credit_state"] == "charged" and state["draft_id"]
    assert left(db, user) == before - 3
    draft = draft_of(db, task)
    assert draft is not None and draft["version"] == 1 and draft["mode"] == "generated"
    assert draft["body"].startswith(FACT)
    assert "98%" not in draft["body"] and "[ADD VERIFIED STAT]" in draft["body"]
    assert draft["hash"] and any(p["verdict"] == "placeholder" for p in draft["passages"])
    versions = db.execute(
        "select version, label from article_versions where draft_id = %s", (draft["id"],)
    ).fetchall()
    assert versions == [(1, "generated")]
    status = db.execute("select status from tasks where id = %s", (task,)).fetchone()
    assert status == ("in_progress",)
    facts = db.execute("select source from evidence_items where text = %s", (FACT,)).fetchall()
    assert facts == [("user",)]  # Facts first went into the evidence list.


def test_an_article_the_guard_rejects_is_not_saved_or_charged(
    api: TestClient, db: Connection
) -> None:
    """FR-5.2: no partial article. Too little survives the fact guard: the credits are released
    and nothing is kept."""
    path, headers, _, task, user = ready(api, db)
    before = left(db, user)
    job = generate(api, path, task, headers).json()
    bad = article(summary="Call 0300 1234567 now.")
    assert work(db, job["id"], writer(bad)) == "failed"
    state = api.get(f"{path}/blog/jobs/{job['id']}", headers=headers).json()
    assert (state["error_code"], state["credit_state"]) == ("article_not_delivered", "released")
    assert left(db, user) == before
    assert draft_of(db, task) is None


def test_a_provider_failure_refunds_and_saves_nothing(api: TestClient, db: Connection) -> None:
    path, headers, _, task, user = ready(api, db)
    before = left(db, user)
    job = generate(api, path, task, headers).json()
    assert work(db, job["id"], writer(status=500)) == "failed"
    assert left(db, user) == before
    assert draft_of(db, task) is None
    state = api.get(f"{path}/blog/jobs/{job['id']}", headers=headers).json()
    assert state["credit_state"] == "released"


def test_a_refresh_keeps_the_old_text_and_costs_again(api: TestClient, db: Connection) -> None:
    path, headers, _, task, user = ready(api, db)
    job = generate(api, path, task, headers).json()
    work(db, job["id"], writer())
    assert code(generate(api, path, task, headers, idempotency_key="key-0002")) == (
        409, "draft_exists",
    )  # fmt: skip
    before = left(db, user)
    refreshed = generate(api, path, task, headers, idempotency_key="key-0003", refresh=True)
    assert refreshed.status_code == 202, refreshed.text
    assert refreshed.json()["type"] == "article_refresh"
    new = article(title="Annual return fees, explained")
    assert work(db, refreshed.json()["id"], writer(new)) == "succeeded"
    assert left(db, user) == before - 3
    draft = draft_of(db, task)
    assert draft is not None and draft["version"] == 2
    assert draft["title"] == "Annual return fees, explained"
    labels = db.execute(
        "select version, label, title from article_versions where draft_id = %s order by 1",
        (draft["id"],),
    ).fetchall()
    assert labels == [(1, "generated", "What an annual return costs"),
                      (2, "refreshed", "Annual return fees, explained")]  # fmt: skip


def test_free_is_view_only(api: TestClient, db: Connection) -> None:
    """BR-46: Free gets 402 with the plan that includes Blog Writer; nothing is reserved."""
    path, headers, brand = setup(api, db)
    _, task = lost_topic(db, brand)
    reply = generate(api, path, task, headers)
    assert code(reply) == (402, "plan_required")
    assert reply.json()["detail"]["required_plan"] == "starter"
    assert db.execute("select count(*) from opt_jobs where task_id = %s", (task,)).fetchone() == (
        0,
    )


def test_without_the_writer_key_nothing_is_reserved(
    api: TestClient, db: Connection, settings: Settings
) -> None:
    path, headers, _, task, user = ready(api, db)
    before = left(db, user)
    settings.anthropic_api_key = SecretStr("")
    reply = generate(api, path, task, headers)
    assert code(reply) == (503, "writer_unavailable")
    assert left(db, user) == before


def test_a_queue_that_is_down_releases_the_credits(
    api: TestClient, db: Connection, queue: Any
) -> None:
    path, headers, _, task, user = ready(api, db)
    before = left(db, user)
    queue.down = True
    assert code(generate(api, path, task, headers)) == (503, "queue_unavailable")
    assert left(db, user) == before


def test_parallel_requests_buy_one_article(api: TestClient, db: Connection) -> None:
    path, headers, _, task, user = ready(api, db)
    before = left(db, user)
    replies: list[Any] = []

    def ask(n: int) -> None:
        replies.append(generate(api, path, task, headers, idempotency_key=f"parallel-{n:04d}"))

    threads = [threading.Thread(target=ask, args=(n,)) for n in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(r.status_code for r in replies).count(202) == 1
    assert left(db, user) == before - 3


def test_unknown_questions_and_topics_are_refused(api: TestClient, db: Connection) -> None:
    path, headers, _, task, user = ready(api, db)
    before = left(db, user)
    unknown = "00000000-0000-4000-8000-000000000000"
    assert code(generate(api, path, task, headers, prompt_ids=[unknown])) == (
        404, "question_not_found",
    )  # fmt: skip
    assert code(generate(api, path, unknown, headers)) == (404, "topic_not_found")
    assert left(db, user) == before


def paid_calls(db: Connection) -> int:
    row = db.execute(
        "select count(*) from llm_calls where purpose in ('article', 'article_refresh')"
    ).fetchone()
    return int(row[0]) if row else 0


def test_a_discard_during_a_refresh_charges_nothing_and_says_so(
    api: TestClient, db: Connection
) -> None:
    """The owner discards the draft while its refresh waits: no paid call, nothing charged, and
    the error says what happened (it does not count as a failed attempt)."""
    path, headers, _, task, user = ready(api, db)
    work(db, generate(api, path, task, headers).json()["id"], writer())
    refreshed = generate(api, path, task, headers, idempotency_key="key-0003", refresh=True)
    before, calls = left(db, user), paid_calls(db)
    db.execute("update article_drafts set discarded_at = now() where task_id = %s", (task,))
    assert work(db, refreshed.json()["id"], writer()) == "failed"
    state = api.get(f"{path}/blog/jobs/{refreshed.json()['id']}", headers=headers).json()
    assert (state["error_code"], state["credit_state"]) == ("draft_discarded", "released")
    assert left(db, user) == before + 3 and paid_calls(db) == calls


def test_an_own_draft_started_meanwhile_wins(api: TestClient, db: Connection) -> None:
    """Write my own while an article is queued: the job stops before the paid call."""
    path, headers, brand, task, user = ready(api, db)
    before = left(db, user)
    job = generate(api, path, task, headers).json()
    db.execute(
        "insert into article_drafts (brand_id, task_id, mode, language, topic, format) "
        "values (%s, %s, 'own', 'en', 'Own', 'guide')",
        (brand, task),
    )
    assert work(db, job["id"], writer()) == "failed"
    state = api.get(f"{path}/blog/jobs/{job['id']}", headers=headers).json()
    assert (state["error_code"], state["credit_state"]) == ("draft_exists", "released")
    assert left(db, user) == before and paid_calls(db) == 0


def test_a_failed_first_article_reopens_the_topic(api: TestClient, db: Connection) -> None:
    path, headers, _, task, _ = ready(api, db)
    job = generate(api, path, task, headers).json()
    status = db.execute("select status from tasks where id = %s", (task,)).fetchone()
    assert status == ("in_progress",)
    work(db, job["id"], writer(status=500))
    status = db.execute("select status from tasks where id = %s", (task,)).fetchone()
    assert status == ("open",)
    actor = db.execute(
        "select actor from task_events where task_id = %s and to_status = 'open'", (task,)
    ).fetchone()
    assert actor == ("system",)


def test_a_competitor_in_a_question_is_not_an_allowed_name(api: TestClient, db: Connection) -> None:
    """The prompt names no other business; the guard must not accept one because a tracked
    question had it."""
    _, _, brand, _, _ = ready(api, db)
    db.execute(
        "insert into competitors (brand_id, domain, name) values (%s, 'taxwise.example', "
        "'Taxwise Partners')",
        (brand,),
    )
    found = _names(db, UUID(brand), [], ["Is Taxwise Partners better for FBR returns?"])
    assert not any("Taxwise" in name for name in found)
    assert any("FBR" in name for name in found)
