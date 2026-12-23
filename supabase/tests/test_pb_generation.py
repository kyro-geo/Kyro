"""Paid Page Builder batches on a real database: reserve, write, check, charge, release (FR-6.3,
FR-6.4, FR-6.5, BR-7, BR-8, BR-12, BR-25, BR-41, UC-12, FT-20, FT-41, FT-103, D-101). The writing
model is a recorded reply in the documented format, built from the request; nothing is called."""

import json
import re
from collections.abc import Callable, Iterator
from decimal import Decimal
from typing import Any
from uuid import UUID

import httpx2
import psycopg
import pytest
from fastapi.testclient import TestClient
from kyro_api import jobs
from kyro_api.improve.generation import fail_abandoned, not_queued
from kyro_api.improve.writer import Writer
from kyro_api.measure.spend import SpendGuard
from kyro_api.page_builder import generation
from kyro_api.page_builder.checks import run as check
from kyro_api.page_builder.generation import run
from kyro_api.settings import Settings
from pydantic import SecretStr
from test_brands_api import code
from test_credits import left
from test_pb_batches import ready, template
from test_pb_quality import words_embedder  # type: ignore[import-not-found]
from test_spot_checks import on_starter

Connection = psycopg.Connection[Any]
CSV = (
    "city,facts,serves_place\n"
    "Lahore,Van based in Gulberg; Arrival within 45 minutes; Geyser repairs in winter,yes\n"
    "Karachi,Office on Tariq Road; Tanker water filters cleaned; Sunday visits by booking,yes\n"
    "Multan,Bore pumps for farmhouses; Two plumbers for big jobs; Visits by appointment,yes\n"
    "Quetta,Gas heater lines checked; Winter pipe lagging; Same-day call back,yes\n"
    "Sialkot,,yes\n"
)
Opening = Callable[[int, dict[str, Any]], str]


def from_facts(number: int, page: dict[str, Any]) -> str:
    return f"{page['title']}: {page['facts'][0]}. {page['facts'][1]}."


def writer(opening: Opening = from_facts, *, status: int = 200) -> Writer:
    """Answers each <page> block of the request with an opening built from its own facts."""

    def answer(request: httpx2.Request) -> httpx2.Response:
        if status != 200:
            return httpx2.Response(status, json={"type": "error", "error": {"type": "api_error"}})
        content = json.loads(request.content)["messages"][0]["content"]
        blocks = re.findall(r'<page number="(\d+)">\n(.*?)\n</page>', content, re.S)
        pages = []
        for number, data in blocks:
            page = json.loads(data)
            pages.append({"number": int(number), "opening": opening(int(number), page),
                          "meta_description": page["facts"][0],
                          "faq_answer": f"Yes. {page['facts'][2]}."})  # fmt: skip
        body = {
            "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-sonnet-5-5",
            "stop_reason": "end_turn",
            "content": [{"type": "text", "text": json.dumps({"pages": pages})}],
            "usage": {"input_tokens": 2_000, "output_tokens": 1_500},
        }  # fmt: skip
        return httpx2.Response(200, json=body)

    return Writer("not-a-real-key", "claude-sonnet-5-5", transport=httpx2.MockTransport(answer))


@pytest.fixture(autouse=True)
def forget_calls(db: Connection) -> Iterator[None]:
    yield
    db.execute("delete from llm_calls where purpose = 'page_builder_page'")


@pytest.fixture
def settings(settings: Settings) -> Settings:
    return settings.model_copy(update={"anthropic_api_key": SecretStr("not-a-real-key")})


def work(db: Connection, job: str, found: Writer, settings: Settings, cap: int = 100) -> str:
    guard = SpendGuard(db, total_cap=Decimal(cap), user_cap=Decimal(cap))
    return run(db, UUID(job), writer=found, guard=guard, embed=words_embedder, settings=settings)


def checked_batch(api: TestClient, db: Connection, settings: Settings, csv: str = CSV,
                  ) -> tuple[str, dict[str, str], Any, str]:  # fmt: skip
    path, headers, user = ready(api, db)
    found = template(api, path, headers)
    batch = api.post(f"{path}/page-builder/templates/{found['id']}/batches", json={"csv": csv},
                     headers=headers).json()  # fmt: skip
    assert check(db, UUID(batch["id"]), embed=words_embedder, settings=settings) == "checked"
    return path, headers, user, batch["id"]


def generate(api: TestClient, path: str, batch: str, headers: dict[str, str],
             key: str = "key-0001") -> Any:  # fmt: skip
    return api.post(f"{path}/page-builder/batches/{batch}/generate",
                    json={"idempotency_key": key}, headers=headers)  # fmt: skip


def pages_of(db: Connection, batch: str) -> dict[str, dict[str, Any]]:
    rows = db.execute(
        "select slug, opening, description, faq, generated_at is not null from pb_pages "
        "where batch_id = %s",
        (batch,),
    ).fetchall()
    return {r[0]: {"opening": r[1], "description": r[2], "faq": r[3], "done": r[4]} for r in rows}


def test_four_pages_reserve_eight_and_are_charged_on_delivery(
    api: TestClient, db: Connection, queue: Any, settings: Settings
) -> None:
    """FT-103 and FR-6.4: a 4-page batch on Pro charges 8 credits after delivery; a retry
    reserves nothing more; running the job twice changes nothing."""
    path, headers, user, batch = checked_batch(api, db, settings)
    before = left(db, user)
    first = generate(api, path, batch, headers)
    assert first.status_code == 202, first.text
    job = first.json()
    assert (job["status"], job["credit_state"], job["credits"], job["pages"]) == (
        "queued", "reserved", 8, 4)  # fmt: skip
    assert generate(api, path, batch, headers).json()["id"] == job["id"]
    assert left(db, user) == before - 8  # Held once.
    assert (jobs.GENERATE_PAGES, job["id"]) in queue.sent
    assert work(db, job["id"], writer(), settings) == "succeeded"
    assert work(db, job["id"], writer(), settings) == "succeeded"
    state = api.get(f"{path}/page-builder/jobs/{job['id']}", headers=headers).json()
    assert (state["credit_state"], state["credits"]) == ("charged", 8)
    assert left(db, user) == before - 8
    pages = pages_of(db, batch)
    assert all(p["done"] for p in pages.values()) and len(pages) == 4
    lahore = pages["plumber-in-lahore"]
    expected = "Plumber in Lahore: Van based in Gulberg. Arrival within 45 minutes."
    assert lahore["opening"] == expected
    assert lahore["faq"] == [{"question": "Do you serve clients in Lahore?",
                              "answer": "Yes. Geyser repairs in winter."}]  # fmt: skip
    found = api.get(f"{path}/page-builder/batches/{batch}", headers=headers).json()
    assert found["status"] == "generated" and all(p["generated"] for p in found["pages"])
    calls = db.execute("select count(*) from llm_calls where purpose = 'page_builder_page'")
    assert calls.fetchone() == (1,)  # Four pages in one call.
    again = generate(api, path, batch, headers, key="key-0002")
    assert code(again) == (409, "nothing_to_write")


def test_only_delivered_pages_are_charged(
    api: TestClient, db: Connection, settings: Settings
) -> None:
    """A page whose opening names another business fails the guard: 3 pages delivered, 6
    credits charged, 2 released. A fact of another row is not evidence on this page."""
    path, headers, user, batch = checked_batch(api, db, settings)
    before = left(db, user)

    def opening(number: int, page: dict[str, Any]) -> str:
        if number == 2:
            return "Unlike Ali Brothers Plumbing, we keep it simple."
        if number == 3:
            return f"{page['title']}: arrival within 45 minutes."  # Lahore's number, not Multan's.
        return from_facts(number, page)

    job = generate(api, path, batch, headers).json()
    assert work(db, job["id"], writer(opening), settings) == "succeeded"
    state = api.get(f"{path}/page-builder/jobs/{job['id']}", headers=headers).json()
    assert (state["credit_state"], state["credits"]) == ("charged", 6)
    assert left(db, user) == before - 6
    pages = pages_of(db, batch)
    assert not pages["plumber-in-karachi"]["done"] and pages["plumber-in-karachi"]["opening"] == ""
    assert "45" not in pages["plumber-in-multan"]["opening"]
    assert "[ADD VERIFIED STAT]" in pages["plumber-in-multan"]["opening"]
    # The page that was not delivered can be written later, for its own 2 credits.
    retry = generate(api, path, batch, headers, key="key-0002").json()
    assert (retry["pages"], retry["credits"]) == (1, 2)


@pytest.mark.parametrize("failure", ["rejected", "provider", "spend_cap"])
def test_nothing_delivered_charges_nothing(
    api: TestClient, db: Connection, settings: Settings, failure: str
) -> None:
    path, headers, user, batch = checked_batch(api, db, settings)
    before = left(db, user)
    job = generate(api, path, batch, headers).json()
    if failure == "rejected":
        found = writer(lambda n, p: "Ali Brothers Plumbing is the best choice.")
    else:
        found = writer(status=500 if failure == "provider" else 200)
    cap = 0 if failure == "spend_cap" else 100
    assert work(db, job["id"], found, settings, cap=cap) == "failed"
    state = api.get(f"{path}/page-builder/jobs/{job['id']}", headers=headers).json()
    assert state["credit_state"] == "released" and left(db, user) == before
    expected = {"rejected": "pages_not_delivered", "spend_cap": "spend_cap_reached"}
    assert state["error_code"] == expected.get(failure, state["error_code"])
    assert state["error_code"]  # A provider failure names its own code.
    assert not any(p["done"] for p in pages_of(db, batch).values())
    after = api.get(f"{path}/page-builder/batches/{batch}", headers=headers).json()
    assert after["status"] == "failed"


def test_plan_size_and_credits_are_checked_before_anything_is_held(
    api: TestClient, db: Connection, settings: Settings
) -> None:
    """FT-41: above the plan's batch size the batch is refused with 402 and the bigger plan;
    Starter is locked; cancelling at the estimate uses nothing."""
    rows = "".join(f"Town {i},Fact {i} one; Fact {i} two; Fact {i} three,yes\n" for i in range(21))
    header = "city,facts,serves_place\n"
    path, headers, user, batch = checked_batch(api, db, settings, header + rows)
    before = left(db, user)
    refused = generate(api, path, batch, headers)
    assert code(refused) == (402, "batch_too_large")
    assert refused.json()["detail"]["required_plan"] == "agency"
    assert left(db, user) == before
    on_starter(db, headers)
    assert code(generate(api, path, batch, headers, key="key-0002"))[0] == 402
    assert db.execute("select count(*) from opt_jobs where brief ->> 'batch_id' = %s",
                      (batch,)).fetchone() == (0,)  # fmt: skip


def test_a_batch_must_be_checked_and_written_once_at_a_time(
    api: TestClient, db: Connection, settings: Settings
) -> None:
    path, headers, user = ready(api, db)
    found = template(api, path, headers)
    batch = api.post(f"{path}/page-builder/templates/{found['id']}/batches", json={"csv": CSV},
                     headers=headers).json()  # fmt: skip
    before = left(db, user)
    assert code(generate(api, path, batch["id"], headers)) == (409, "batch_not_checked")
    check(db, UUID(batch["id"]), embed=words_embedder, settings=settings)
    first = generate(api, path, batch["id"], headers)
    assert first.status_code == 202
    second = generate(api, path, batch["id"], headers, key="key-0002")
    assert code(second) == (409, "generation_in_progress")
    assert left(db, user) == before - 8  # Only the first reservation is held.


def test_without_the_writing_key_nothing_starts(
    api: TestClient, db: Connection, settings: Settings
) -> None:
    from kyro_api.settings import get_settings

    path, headers, user, batch = checked_batch(api, db, settings)
    before = left(db, user)
    api.app.dependency_overrides[get_settings] = lambda: settings.model_copy(  # type: ignore[attr-defined]
        update={"anthropic_api_key": SecretStr("")}
    )
    try:
        assert code(generate(api, path, batch, headers)) == (503, "writer_unavailable")
    finally:
        api.app.dependency_overrides[get_settings] = lambda: settings  # type: ignore[attr-defined]
    assert left(db, user) == before


@pytest.mark.parametrize("ending", ["crash", "no_key"])
def test_a_job_that_ends_without_settling_frees_the_batch(
    api: TestClient, db: Connection, settings: Settings, ending: str
) -> None:
    """A worker that dies (its hold runs out, the job is failed as abandoned) or one without the
    writing key must not leave the batch 'generating' for ever."""
    path, headers, user, batch = checked_batch(api, db, settings)
    before = left(db, user)
    job = generate(api, path, batch, headers).json()
    if ending == "crash":
        db.execute("update opt_jobs set status = 'running' where id = %s", (job["id"],))
        db.execute("update credit_reservations set expires_at = now() - interval '1 minute' "
                   "where id = (select reservation_id from opt_jobs where id = %s)",
                   (job["id"],))  # fmt: skip
        from kyro_api import credits

        credits.release_expired(db)
        assert fail_abandoned(db) == 1
    else:
        assert not_queued(db, UUID(job["id"]), "writer_unavailable")
    assert left(db, user) == before
    assert generation.release_stuck(db) == 1
    found = api.get(f"{path}/page-builder/batches/{batch}", headers=headers).json()
    assert found["status"] == "failed"
    again = generate(api, path, batch, headers, key="key-0002")
    assert again.status_code == 202, again.text


def test_a_stuck_batch_is_freed_when_the_owner_tries_again(
    api: TestClient, db: Connection, settings: Settings
) -> None:
    path, headers, _user, batch = checked_batch(api, db, settings)
    job = generate(api, path, batch, headers).json()
    assert not_queued(db, UUID(job["id"]), "writer_unavailable")  # No sweep has run yet.
    assert generate(api, path, batch, headers, key="key-0002").status_code == 202


def test_two_requests_with_one_key_share_one_job_and_keep_its_credits(
    api: TestClient, db: Connection, settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The second request read the batch before the first committed: it gets the same
    reservation, loses the race, and must return the first job without releasing its hold."""
    path, headers, user, batch = checked_batch(api, db, settings)
    before = left(db, user)
    first = generate(api, path, batch, headers).json()
    db.execute("update pb_batches set status = 'checked' where id = %s", (batch,))  # Stale read.
    monkeypatch.setattr(generation, "_job_for_key", lambda *args: None)
    second = generate(api, path, batch, headers)
    assert second.status_code == 202, second.text
    assert second.json()["id"] == first["id"]
    assert second.json()["credit_state"] == "reserved"
    assert left(db, user) == before - 8
