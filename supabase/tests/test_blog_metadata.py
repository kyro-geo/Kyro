"""Suggest metadata on a real database: 1 credit, charged only on delivery, never twice for one
key, every field through the fact guard (FR-5.3, BR-7, BR-12, BR-25, D-086). The writing model
is a recorded reply in the documented format; nothing is called."""

import json
from collections.abc import Iterator
from decimal import Decimal
from typing import Any

import httpx2
import psycopg
import pytest
from fastapi.testclient import TestClient
from kyro_api.blog.metadata import get_spend_guard, get_writer
from kyro_api.improve.writer import Writer
from kyro_api.measure.spend import SpendGuard
from test_blog_drafts import generated
from test_blog_generation import forget_calls, settings  # noqa: F401 - fixtures
from test_brands_api import code
from test_credits import left

Connection = psycopg.Connection[Any]
GOOD = {
    "meta_title": "Annual return fees for salaried people",
    "meta_description": "Annual returns cost Rs 15,000 for salaried people.",
    "slug": "annual-return-fees", "focus_keyword": "annual return fees",
    "og_title": "Annual return fees", "og_description": "What an annual return costs.",
}  # fmt: skip


@pytest.fixture(autouse=True)
def forget_metadata_calls(db: Connection) -> Iterator[None]:
    db.execute("delete from llm_calls where purpose = 'suggest_metadata'")
    yield
    db.execute("delete from llm_calls where purpose = 'suggest_metadata'")


def replying(
    api: TestClient,
    db: Connection,
    reply: dict[str, str] | None,
    status: int = 200,
    *,
    stop: str = "end_turn",
    cap: Decimal = Decimal(100),
    before_save: Any = None,
) -> list[int]:
    calls: list[int] = []

    def answer(request: httpx2.Request) -> httpx2.Response:
        calls.append(1)
        if before_save is not None:
            before_save()
        if status != 200:
            return httpx2.Response(status, json={"type": "error", "error": {"type": "api_error"}})
        return httpx2.Response(200, json={
            "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-sonnet-5-5",
            "stop_reason": stop, "content": [{"type": "text", "text": json.dumps(reply)}],
            "usage": {"input_tokens": 2_000, "output_tokens": 300},
        })  # fmt: skip

    found = Writer("not-a-real-key", "claude-sonnet-5-5", transport=httpx2.MockTransport(answer))
    overrides = api.app.dependency_overrides  # type: ignore[attr-defined]
    overrides[get_writer] = lambda: found
    overrides[get_spend_guard] = lambda: SpendGuard(db, cap, cap)
    return calls


def suggest(api: TestClient, path: str, draft: str, headers: dict[str, str], key: str) -> Any:
    return api.post(f"{path}/blog/drafts/{draft}/metadata", json={"idempotency_key": key},
                    headers=headers)  # fmt: skip


def test_metadata_costs_one_credit_once(api: TestClient, db: Connection) -> None:
    path, headers, _, user, draft = generated(api, db)
    calls = replying(api, db, GOOD)
    before = left(db, user)
    first = suggest(api, path, draft, headers, "meta-0001")
    assert first.status_code == 200, first.text
    found = first.json()
    assert found["charged"] and found["left_out"] == []
    assert found["draft"]["seo"]["meta_title"] == GOOD["meta_title"]
    assert found["draft"]["versions"][0]["label"] == "metadata"
    assert left(db, user) == before - 1
    again = suggest(api, path, draft, headers, "meta-0001")
    assert again.status_code == 200 and not again.json()["charged"]
    assert left(db, user) == before - 1 and len(calls) == 1  # No second call, no second charge.
    logged = db.execute(
        "select model_id from llm_calls where purpose = 'suggest_metadata'"
    ).fetchall()
    assert logged == [("claude-sonnet-5-5",)]


def test_unsupported_metadata_is_not_charged(api: TestClient, db: Connection) -> None:
    """BR-25: a description with an invented number and a rival's name is left out; without a
    description nothing is delivered and the credit is released."""
    path, headers, _, user, draft = generated(api, db)
    old = db.execute("select seo, version from article_drafts where id = %s", (draft,)).fetchone()
    replying(api, db, GOOD | {"meta_description": "Taxwise Partners charge 30% less, call now."})
    before = left(db, user)
    assert code(suggest(api, path, draft, headers, "meta-0002")) == (
        422, "metadata_not_delivered",
    )  # fmt: skip
    assert left(db, user) == before
    now = db.execute("select seo, version from article_drafts where id = %s", (draft,)).fetchone()
    assert now == old


def test_an_unsupported_slug_is_rebuilt_and_kept_fields_merge(
    api: TestClient, db: Connection
) -> None:
    path, headers, _, _, draft = generated(api, db)
    replying(api, db, GOOD | {"slug": "call-0300-1234567", "og_description": "Call 0300 1234567."})
    found = suggest(api, path, draft, headers, "meta-0003").json()
    seo = found["draft"]["seo"]
    assert seo["slug"] == "annual-return-fees"
    assert "1234567" not in json.dumps(seo)
    assert found["left_out"] == ["og_description"]
    assert seo["og_description"] == "What it costs."  # The article's own text is kept.


def test_a_provider_failure_charges_nothing(api: TestClient, db: Connection) -> None:
    path, headers, _, user, draft = generated(api, db)
    replying(api, db, None, status=500)
    before = left(db, user)
    response = suggest(api, path, draft, headers, "meta-0004")
    assert response.status_code == 503
    assert left(db, user) == before


def test_without_the_writer_nothing_is_reserved(api: TestClient, db: Connection) -> None:
    path, headers, _, user, draft = generated(api, db)
    api.app.dependency_overrides[get_writer] = lambda: None  # type: ignore[attr-defined]
    before = left(db, user)
    assert code(suggest(api, path, draft, headers, "meta-0005")) == (503, "writer_unavailable")
    assert left(db, user) == before


def test_free_is_refused(api: TestClient, db: Connection) -> None:
    path, headers, _, user, draft = generated(api, db)
    replying(api, db, GOOD)
    db.execute("delete from subscriptions where user_id = %s", (user,))
    assert code(suggest(api, path, draft, headers, "meta-0006")) == (402, "plan_required")


def test_the_spend_cap_and_a_cut_off_reply_charge_nothing(api: TestClient, db: Connection) -> None:
    path, headers, _, user, draft = generated(api, db)
    before = left(db, user)
    calls = replying(api, db, GOOD, cap=Decimal(0))
    assert code(suggest(api, path, draft, headers, "meta-0007")) == (429, "spend_cap_reached")
    assert calls == [] and left(db, user) == before
    replying(api, db, GOOD, stop="max_tokens")
    assert code(suggest(api, path, draft, headers, "meta-0008")) == (503, "rewrite_cut_short")
    assert left(db, user) == before
    paid = db.execute("select count(*) from llm_calls where purpose = 'suggest_metadata'")
    assert paid.fetchone() == (1,)  # The cut-off call was paid, logged and not charged.
    again = suggest(api, path, draft, headers, "meta-0008")
    assert code(again) == (409, "not_delivered")


def test_a_draft_discarded_meanwhile_is_not_found(api: TestClient, db: Connection) -> None:
    path, headers, _, user, draft = generated(api, db)
    before = left(db, user)

    def discard() -> None:
        db.execute("update article_drafts set discarded_at = now() where id = %s", (draft,))

    replying(api, db, GOOD, before_save=discard)
    assert code(suggest(api, path, draft, headers, "meta-0009")) == (404, "draft_not_found")
    assert left(db, user) == before


def test_a_placeholder_alone_is_not_a_title(api: TestClient, db: Connection) -> None:
    path, headers, _, user, draft = generated(api, db)
    replying(api, db, GOOD | {"meta_title": "[ADD VERIFIED STAT]"})
    before = left(db, user)
    assert code(suggest(api, path, draft, headers, "meta-0010")) == (
        422, "metadata_not_delivered",
    )  # fmt: skip
    assert left(db, user) == before
