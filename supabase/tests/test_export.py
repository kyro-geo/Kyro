"""Change sets and export (FR-4.6, FR-4.13, API-11, D-064): accepted edits only, refused when the
page changed after the edits were written, files that never run anything."""

import io
import zipfile
from typing import Any

import psycopg
from fastapi.testclient import TestClient
from kyro_api.improve.export import Applied, fragment
from test_generation import (  # noqa: F401  (fixtures)
    GOOD,
    INVENTED,
    forget_calls,
    generate,
    settings,
    setup,
    user_of,
    work,
    writer,
)

Connection = psycopg.Connection[Any]


def accepted_job(api: TestClient, db: Connection) -> tuple[str, dict, str]:  # type: ignore[type-arg]
    path, headers, brand, task = setup(api, db)
    user_of(db, brand)
    job = generate(api, path, task, headers).json()["id"]
    assert work(db, job, writer([GOOD, INVENTED])) == "succeeded"
    edits = api.get(f"{path}/opt-jobs/{job}", headers=headers).json()["edits"]
    decided = api.post(f"{path}/edits/{edits[0]['id']}/decision",
                       json={"decision": "accepted"}, headers=headers)  # fmt: skip
    assert decided.status_code == 200, decided.text
    return path, headers, job


def test_a_change_set_holds_only_accepted_edits(api: TestClient, db: Connection) -> None:
    path, headers, job = accepted_job(api, db)
    made = api.post(f"{path}/opt-jobs/{job}/change-set", headers=headers)
    assert made.status_code == 201, made.text
    body = made.json()
    assert body["export_kind"] is None and len(body["blocks"]) == 1
    after = body["blocks"][0]["after"]
    assert after.startswith(GOOD["proposed"]) and "98%" not in after
    assert "Our fees are fair." in body["blocks"][0]["before"]
    assert body["html"].startswith("<p>") and GOOD["proposed"] in body["html"]
    again = api.post(f"{path}/opt-jobs/{job}/change-set", headers=headers)
    assert again.json()["id"] == body["id"]  # Made once.
    read = api.get(f"{path}/change-sets/{body['id']}", headers=headers)
    assert read.status_code == 200 and read.json() == body

    files = {
        kind: api.get(f"{path}/change-sets/{body['id']}/export", params={"format": kind},
                      headers=headers)
        for kind in ("txt", "html", "docx")
    }  # fmt: skip
    assert all(f.status_code == 200 for f in files.values())
    assert GOOD["proposed"] in files["txt"].text
    assert files["html"].headers["x-content-type-options"] == "nosniff"
    assert "<script" not in files["html"].text
    with zipfile.ZipFile(io.BytesIO(files["docx"].content)) as package:
        assert "Rs 5,000" in package.read("word/document.xml").decode()
    row = db.execute("select export_kind from change_sets where id = %s", (body["id"],)).fetchone()
    assert row == ("download",)


def test_a_changed_page_refuses_the_change_set(api: TestClient, db: Connection) -> None:
    path, headers, job = accepted_job(api, db)
    db.execute(
        "update passages set text = 'Fees changed.' where id = "
        "(select passage_id from edits where job_id = %s limit 1)",
        (job,),
    )
    stale = api.post(f"{path}/opt-jobs/{job}/change-set", headers=headers)
    assert stale.status_code == 409 and stale.json()["detail"]["code"] == "page_changed"


def test_nothing_accepted_and_other_brands(api: TestClient, db: Connection) -> None:
    path, headers, brand, task = setup(api, db)
    user_of(db, brand)
    job = generate(api, path, task, headers).json()["id"]
    work(db, job, writer([GOOD]))
    none = api.post(f"{path}/opt-jobs/{job}/change-set", headers=headers)
    assert none.status_code == 409 and none.json()["detail"]["code"] == "nothing_accepted"
    other_path, other_headers, _, _ = setup(api, db)
    assert api.post(f"{other_path}/opt-jobs/{job}/change-set",
                    headers=other_headers).status_code == 404  # fmt: skip


FAQ = {
    "question_number": 1, "question": "What does a return cost?",
    "answer": "A return costs from Rs 5,000.", "evidence": [], "why": "Answers a lost question.",
}  # fmt: skip


def test_an_faq_is_stored_labelled_and_exported_with_its_question(  # FR-4.3, FT-36
    api: TestClient, db: Connection
) -> None:
    path, headers, brand, task = setup(api, db)
    user_of(db, brand)
    job = generate(api, path, task, headers).json()["id"]
    assert work(db, job, writer([GOOD], faqs=[FAQ])) == "succeeded"
    edits = api.get(f"{path}/opt-jobs/{job}", headers=headers).json()["edits"]
    (pair,) = [e for e in edits if e["kind"] == "faq"]
    assert pair["question"] == FAQ["question"] and pair["answers"] == "question 0"
    assert pair["verdict"] == "accepted" and pair["original"] == ""
    for edit in edits:
        api.post(f"{path}/edits/{edit['id']}/decision", json={"decision": "accepted"},
                 headers=headers)  # fmt: skip
    change = api.post(f"{path}/opt-jobs/{job}/change-set", headers=headers).json()
    assert f"{FAQ['question']}\n{FAQ['answer']}" in change["blocks"][0]["after"]


def test_an_faq_question_with_an_unverified_fact_cannot_be_used(  # review finding 1
    api: TestClient, db: Connection
) -> None:
    path, headers, brand, task = setup(api, db)
    user_of(db, brand)
    job = generate(api, path, task, headers).json()["id"]
    asked = FAQ | {"question": "Why do 70% of Lahore firms pick us?"}
    assert work(db, job, writer([GOOD], faqs=[asked])) == "succeeded"
    (pair,) = [e for e in api.get(f"{path}/opt-jobs/{job}", headers=headers).json()["edits"]
               if e["kind"] == "faq"]  # fmt: skip
    assert "70%" not in pair["question"]
    used = api.post(f"{path}/edits/{pair['id']}/decision",
                    json={"decision": "accepted", "confirm": True}, headers=headers)  # fmt: skip
    assert used.status_code == 409 and used.json()["detail"]["code"] == "evidence_needed"


def test_the_html_to_copy_holds_escaped_text_only() -> None:
    hostile = "<script>alert(1)</script> & <img src=x onerror=alert(1)>\nsecond line\n\nnext"
    assert fragment([Applied("", hostile)]) == (
        "<p>&lt;script&gt;alert(1)&lt;/script&gt; &amp; &lt;img src=x onerror=alert(1)&gt;<br>\n"
        "second line</p>\n<p>next</p>"
    )
