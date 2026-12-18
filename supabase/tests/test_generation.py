"""Paid rewrites on a real database: reserve, write, check, charge, decide, refund (FR-4.2,
FR-4.8, FR-10.7, BR-12, BR-25, API-10, FT-28, FT-30, FT-31, D-062). The writing model is a
recorded reply in the documented format; nothing is called."""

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
from kyro_api import credits, jobs
from kyro_api.entitlements import load
from kyro_api.improve.generation import decide, not_queued, run
from kyro_api.improve.store import diagnose_brand
from kyro_api.improve.writer import Writer
from kyro_api.measure.spend import SpendGuard
from kyro_api.settings import Settings
from pydantic import SecretStr
from test_brands_api import login, prepare
from test_credits import left
from test_improve_diagnosis import Embed, answered, site
from test_spot_checks import on_starter

Connection = psycopg.Connection[Any]
PASSAGE = "Our fees are fair. Fees start at Rs 5,000 per return. Returns are filed within 3 days."
GOOD = {
    "original": "Our fees are fair.",
<<<<<<< HEAD
    "proposed": "A tax return costs from Rs 5,000 and is filed within 3 days.",
=======
    "proposed": "A return costs from Rs 5,000 and is filed within 3 days.",
>>>>>>> origin/main
    "evidence": [],
    "why": "Answers the price question first.",
}
INVENTED = {
    "original": "",
    "proposed": "98% of our clients get a refund.",
    "evidence": [],
    "why": "Adds a result.",
}
DROPS_PRICE = {
    "original": "Fees start at Rs 5,000 per return.",
    "proposed": "Fees are low.",
    "evidence": [],
    "why": "Shorter.",
}


@pytest.fixture(autouse=True)
def forget_calls(db: Connection) -> Iterator[None]:
    """The log of paid calls outlives the test's users; other tests count the whole log."""
    yield
    db.execute("delete from llm_calls where purpose = 'rewrite_section'")


@pytest.fixture
def settings(settings: Settings) -> Settings:
    return settings.model_copy(update={"anthropic_api_key": SecretStr("not-a-real-key")})


def writer(edits: list[dict[str, Any]], stop: str = "end_turn") -> Writer:
    body = {
        "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-sonnet-5-5",
        "stop_reason": stop, "content": [{"type": "text", "text": json.dumps({"edits": edits})}],
        "usage": {"input_tokens": 3_000, "output_tokens": 1_000},
    }  # fmt: skip
    transport = httpx2.MockTransport(lambda request: httpx2.Response(200, json=body))
    return Writer("not-a-real-key", "claude-sonnet-5-5", transport=transport)


def setup(api: TestClient, db: Connection, *, starter: bool = True) -> tuple[str, dict, str, str]:  # type: ignore[type-arg]
    headers = login(db)
    if starter:
        on_starter(db, headers)
    path = prepare(api, headers)
    brand = path.rsplit("/", 1)[1]
    _, pages = site(db, brand)
    answered(db, brand, "question 0", named=False)
    diagnose_brand(db, UUID(brand), Embed)
    db.execute("update passages set text = %s where page_id = %s", (PASSAGE, pages[0]))
    task = db.execute(
        "select id from tasks where brand_id = %s and dedupe_key = %s", (brand, f"page:{pages[0]}")
    ).fetchone()
    assert task is not None
    db.execute("update tasks set kind = 'rewrite' where id = %s", (task[0],))
    return path, headers, brand, str(task[0])


def user_of(db: Connection, brand: str) -> UUID:
    """The brand's owner, with this month's credits granted (they are granted on first use)."""
    row = db.execute("select user_id from brands where id = %s", (brand,)).fetchone()
    assert row is not None
    user = UUID(str(row[0]))
    credits.ensure_monthly_credits(db, load(db, user))
    return user


def work(db: Connection, job: str, found: Writer) -> str:
    guard = SpendGuard(db, total_cap=Decimal(100), user_cap=Decimal(100))
    return run(db, UUID(job), writer=found, guard=guard, embed=Embed)


def generate(api: TestClient, path: str, task: str, headers: dict, key: str = "key-0001") -> Any:  # type: ignore[type-arg]
    return api.post(
        f"{path}/opt-tasks/{task}/generate", json={"idempotency_key": key}, headers=headers
    )


def test_credits_are_reserved_once_and_charged_on_delivery(
    api: TestClient, db: Connection, queue: Any
) -> None:
    path, headers, brand, task = setup(api, db)
    user = user_of(db, brand)
    before = left(db, user)
    first = generate(api, path, task, headers)
    assert first.status_code == 202, first.text
    again = generate(api, path, task, headers)
    assert again.json()["id"] == first.json()["id"]
    assert first.json()["credit_state"] == "reserved" and first.json()["credits"] == 2
    assert left(db, user) == before - 2
    assert [s for s in queue.sent if s[0] == jobs.GENERATE] == [
        (jobs.GENERATE, first.json()["id"])
    ] * 2

    assert work(db, first.json()["id"], writer([GOOD, INVENTED])) == "succeeded"
    job = api.get(f"{path}/opt-jobs/{first.json()['id']}", headers=headers).json()
    assert job["status"] == "succeeded" and job["credit_state"] == "charged"
    assert [e["verdict"] for e in job["edits"]] == ["accepted", "placeholder"]
    assert "98" not in job["edits"][1]["proposed"]
    assert all(e["source_hash"] for e in db.execute(
        "select json_build_object('source_hash', source_hash) from edits where job_id = %s",
        (first.json()["id"],),
    ).fetchone() or [])  # fmt: skip
    assert left(db, user) == before - 2
    # A second run of the same job changes nothing and charges nothing more.
    assert work(db, first.json()["id"], writer([GOOD])) == "succeeded"
    assert left(db, user) == before - 2
    calls = db.execute(
        "select model_id, status from llm_calls where brand_id = %s", (brand,)
    ).fetchall()
    assert calls == [("claude-sonnet-5-5", "succeeded")]


def test_decisions_and_a_refund_when_every_edit_is_rejected(
    api: TestClient, db: Connection
) -> None:
    path, headers, brand, task = setup(api, db)
    user = user_of(db, brand)
    before = left(db, user)
    job = generate(api, path, task, headers).json()["id"]
    work(db, job, writer([GOOD, INVENTED, DROPS_PRICE]))
    edits = api.get(f"{path}/opt-jobs/{job}", headers=headers).json()["edits"]
    accepted, placeholder, rejected = (e["id"] for e in edits)
    assert [e["verdict"] for e in edits] == ["accepted", "placeholder", "rejected"]

    def decide(edit: str, **body: Any) -> Any:
        return api.post(f"{path}/edits/{edit}/decision", json=body, headers=headers)

    assert decide(rejected, decision="accepted").json()["detail"]["code"] == "edit_rejected"
    assert decide(placeholder, decision="accepted").json()["detail"]["code"] == "evidence_needed"
    assert decide(accepted, decision="rejected").status_code == 200
    assert decide(accepted, decision="accepted").json()["detail"]["code"] == "already_decided"
    assert left(db, user) == before - 2  # One edit is still open.
    assert decide(placeholder, decision="rejected").status_code == 200
    state = api.get(f"{path}/opt-jobs/{job}", headers=headers).json()["credit_state"]
    assert state == "refunded" and left(db, user) == before


def test_a_filled_placeholder_can_be_accepted(api: TestClient, db: Connection) -> None:
    path, headers, _, task = setup(api, db)
    job = generate(api, path, task, headers).json()["id"]
    work(db, job, writer([INVENTED]))
    (edit,) = api.get(f"{path}/opt-jobs/{job}", headers=headers).json()["edits"]
    done = api.post(
        f"{path}/edits/{edit['id']}/decision",
        json={"decision": "accepted", "final_text": "Most clients get a refund."},
        headers=headers,
    )
    assert done.status_code == 200 and done.json()["final_text"] == "Most clients get a refund."


def test_nothing_usable_releases_the_credits(api: TestClient, db: Connection) -> None:
    path, headers, brand, task = setup(api, db)
    user = user_of(db, brand)
    before = left(db, user)
    job = generate(api, path, task, headers).json()["id"]
    assert work(db, job, writer([DROPS_PRICE])) == "failed"
    state = api.get(f"{path}/opt-jobs/{job}", headers=headers).json()
    assert (state["status"], state["error_code"], state["credit_state"]) == (
        "failed", "all_edits_rejected", "released",
    )  # fmt: skip
    assert [e["verdict"] for e in state["edits"]] == ["rejected"]  # Shown with its reason.
    assert left(db, user) == before


def test_a_refusal_releases_the_credits_and_logs_its_cost(api: TestClient, db: Connection) -> None:
    path, headers, brand, task = setup(api, db)
    user = user_of(db, brand)
    before = left(db, user)
    job = generate(api, path, task, headers).json()["id"]
    assert work(db, job, writer([GOOD], stop="refusal")) == "failed"
    state = api.get(f"{path}/opt-jobs/{job}", headers=headers).json()
    assert (state["error_code"], state["credit_state"]) == ("rewrite_refused", "released")
    assert left(db, user) == before
    cost = db.execute("select cost_usd from llm_calls where brand_id = %s", (brand,)).fetchone()
    assert cost is not None and cost[0] > 0


def test_gates(api: TestClient, db: Connection, queue: Any) -> None:
    path, headers, brand, task = setup(api, db, starter=False)
    free = generate(api, path, task, headers)
    assert free.status_code == 402 and free.json()["detail"]["required_plan"]

    path, headers, brand, task = setup(api, db)
    technical = db.execute(
        "update tasks set kind = 'technical' where id = %s returning id", (task,)
    ).fetchone()
    assert technical is not None
    assert generate(api, path, task, headers).json()["detail"]["code"] == "not_rewritable"
    db.execute("update tasks set kind = 'rewrite' where id = %s", (task,))

    other_path, other_headers, _, _ = setup(api, db)
    assert generate(api, other_path, task, other_headers).status_code == 404
    queue.down = True
    user = user_of(db, brand)
    before = left(db, user)
    down = generate(api, path, task, headers, key="key-0002")
    assert down.status_code == 503
    assert left(db, user) == before


def test_two_rejections_at_once_still_refund(
    api: TestClient, db: Connection, database_url: str
) -> None:
    """Review finding: both requests saw the other edit as open, and nobody refunded."""
    path, headers, brand, task = setup(api, db)
    user = user_of(db, brand)
    before = left(db, user)
    job = generate(api, path, task, headers).json()["id"]
    work(db, job, writer([GOOD, INVENTED]))
    edits = [e["id"] for e in api.get(f"{path}/opt-jobs/{job}", headers=headers).json()["edits"]]
    barrier = threading.Barrier(len(edits))
    answers: list[int] = []

    def reject(edit: str) -> None:
        with psycopg.connect(database_url, autocommit=True) as own:
            barrier.wait()
            decide(own, brand_id=UUID(brand), edit_id=UUID(edit), decision="rejected",
                   final_text=None, confirm=False)  # fmt: skip
            answers.append(1)

    threads = [threading.Thread(target=reject, args=(e,)) for e in edits]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(answers) == 2
    assert api.get(f"{path}/opt-jobs/{job}", headers=headers).json()["credit_state"] == "refunded"
    assert left(db, user) == before


def test_a_second_delivery_never_reopens_a_settled_job(api: TestClient, db: Connection) -> None:
    path, headers, _, task = setup(api, db)
    job = generate(api, path, task, headers).json()["id"]
    assert work(db, job, writer([DROPS_PRICE])) == "failed"
    assert work(db, job, writer([GOOD])) == "failed"
    state = api.get(f"{path}/opt-jobs/{job}", headers=headers).json()
    assert (state["status"], state["error_code"]) == ("failed", "all_edits_rejected")
    # A job a worker has started is not failed by a late queue error.
    other = generate(api, path, task, headers, key="key-0003").json()["id"]
    db.execute("update opt_jobs set status = 'running' where id = %s", (other,))
    not_queued(db, UUID(other))
    assert api.get(f"{path}/opt-jobs/{other}", headers=headers).json()["credit_state"] == "reserved"


def test_retries_stop_after_three_rejected_attempts(api: TestClient, db: Connection) -> None:
    path, headers, _, task = setup(api, db)
    for i in range(3):
        job = generate(api, path, task, headers, key=f"key-100{i}").json()["id"]
        assert work(db, job, writer([DROPS_PRICE])) == "failed"
    stopped = generate(api, path, task, headers, key="key-1009")
    assert stopped.status_code == 429 and stopped.json()["detail"]["code"] == "too_many_attempts"


def test_final_text_may_have_lines_but_no_unfilled_placeholder(
    api: TestClient, db: Connection
) -> None:
    path, headers, _, task = setup(api, db)
    job = generate(api, path, task, headers).json()["id"]
    work(db, job, writer([GOOD, INVENTED]))
    good, placeholder = api.get(f"{path}/opt-jobs/{job}", headers=headers).json()["edits"]

    def accept(edit: str, text: str) -> Any:
        return api.post(
            f"{path}/edits/{edit}/decision",
            json={"decision": "accepted", "final_text": text},
            headers=headers,
        )

    for partial in ("[add verified stat of clients", "[ ADD VERIFIED QUOTE"):
        assert accept(placeholder["id"], partial).json()["detail"]["code"] == "evidence_needed"
    assert accept(good["id"], "Line one.\x00").status_code == 422
<<<<<<< HEAD
    done = accept(good["id"], "A tax return costs from Rs 5,000.\nFiled within 3 days.")
=======
    done = accept(good["id"], "A return costs from Rs 5,000.\nFiled within 3 days.")
>>>>>>> origin/main
    assert done.status_code == 200 and "\n" in done.json()["final_text"]


def test_one_generation_in_flight_per_task(api: TestClient, db: Connection) -> None:
    path, headers, brand, task = setup(api, db)
    user = user_of(db, brand)
    first = generate(api, path, task, headers).json()["id"]
    before = left(db, user)
    busy = generate(api, path, task, headers, key="key-0004")
    assert busy.status_code == 409 and busy.json()["detail"]["code"] == "generation_in_progress"
    assert left(db, user) == before  # Nothing held for the refused request.
    work(db, first, writer([DROPS_PRICE]))
    for i in range(2):
        job = generate(api, path, task, headers, key=f"key-200{i}").json()["id"]
        work(db, job, writer([DROPS_PRICE]))
    assert generate(api, path, task, headers, key="key-2009").status_code == 429
    # The same request again still gets its own job after the cap.
    assert generate(api, path, task, headers).json()["id"] == first


def test_an_edited_marker_still_blocks_an_accept(api: TestClient, db: Connection) -> None:
    path, headers, _, task = setup(api, db)
    job = generate(api, path, task, headers).json()["id"]
    work(db, job, writer([INVENTED]))
    (edit,) = api.get(f"{path}/opt-jobs/{job}", headers=headers).json()["edits"]
    answer = api.post(
        f"{path}/edits/{edit['id']}/decision",
        json={"decision": "accepted", "final_text": "About ADD VERIFIED STAT] of clients\r\nok"},
        headers=headers,
    )
    assert answer.json()["detail"]["code"] == "evidence_needed"
