"""Article drafts on a real database: open, autosave, history, restore, free checks, Write my own
and discard with its refund (FR-5.3, FR-5.5, BR-12, BR-25, UC-32, FT-66, FT-85, D-086)."""

from typing import Any

import psycopg
from fastapi.testclient import TestClient
from test_blog_generation import (  # noqa: F401 - the fixtures, too
    FACT,
    draft_of,
    forget_calls,
    generate,
    ready,
    settings,
    work,
    writer,
)
from kyro_api.blog.drafts import DISCARD_REFUNDS_PER_30_DAYS
from test_blog_topics import setup
from test_brands_api import code, login, prepare
from test_credits import left
from test_spot_checks import on_starter

Connection = psycopg.Connection[Any]
OWN = (
    "We file returns for salaried people.\n\n## What it costs\n\n" + FACT + "\n\n"
    "We filed 4,000 returns last year.\n\n## FAQs\n\n### Can I file myself?\n\n"
    "Yes, but check the scope first."
)


def generated(api: TestClient, db: Connection) -> tuple[str, dict[str, str], str, Any, str]:
    path, headers, _, task, user = ready(api, db)
    job = generate(api, path, task, headers).json()
    assert work(db, job["id"], writer()) == "succeeded"
    draft = draft_of(db, task)
    assert draft is not None
    return path, headers, task, user, str(draft["id"])


def test_autosave_keeps_every_version_and_restore_adds_one(api: TestClient, db: Connection) -> None:
    path, headers, _, _, draft = generated(api, db)
    url = f"{path}/blog/drafts/{draft}"
    opened = api.get(url, headers=headers).json()
    assert opened["version"] == 1 and opened["evidence_changed"] is False
    saved = api.put(url, json={"base_version": 1, "title": "Mine", "body": "New text.",
                               "seo": {"slug": "mine"}}, headers=headers)  # fmt: skip
    assert saved.status_code == 200, saved.text
    assert (saved.json()["version"], saved.json()["body"]) == (2, "New text.")
    stale = api.put(url, json={"base_version": 1, "title": "Old tab", "body": "x"},
                    headers=headers)  # fmt: skip
    assert code(stale) == (409, "draft_changed")
    restored = api.post(f"{url}/restore", json={"version": 1}, headers=headers).json()
    assert restored["version"] == 3 and restored["body"].startswith(FACT)
    assert [(v["version"], v["label"]) for v in restored["versions"]] == [
        (3, "restored"), (2, "saved"), (1, "generated")
    ]  # fmt: skip


def test_changed_evidence_asks_for_a_regeneration(api: TestClient, db: Connection) -> None:
    path, headers, _, _, draft = generated(api, db)
    db.execute("update evidence_items set deleted_at = now() where text = %s", (FACT,))
    assert api.get(f"{path}/blog/drafts/{draft}", headers=headers).json()["evidence_changed"]


def test_checks_rerun_free_and_build_schema_from_visible_faqs(
    api: TestClient, db: Connection
) -> None:
    """FT-66: Checks, SEO and Schema on a generated article, with no credit used."""
    path, headers, _, user, draft = generated(api, db)
    before = left(db, user)
    checks = api.get(f"{path}/blog/drafts/{draft}/checks", headers=headers).json()
    assert left(db, user) == before
    assert checks["state"] == "checked"
    passed = {c["id"]: c["passed"] for c in checks["checks"]}
    assert passed["answer_first"] and passed["headings"] and passed["faq"]
    assert passed["title_length"] and passed["keyword_slug"]
    assert checks["placeholders"] >= 1  # The planted "98%" became a placeholder.
    kinds = [s["type"] for s in checks["schema_blocks"]]
    assert kinds == ["Article", "FAQPage"]
    faq = next(s for s in checks["schema_blocks"] if s["type"] == "FAQPage")
    assert "Can I file myself?" in faq["json_ld"] and faq["valid"]
    article = checks["schema_blocks"][0]
    assert "[ADD AUTHOR]" in article["json_ld"]  # Never invented.


def test_write_my_own_is_free_unchanged_and_flagged(api: TestClient, db: Connection) -> None:
    """FT-85 and UC-32: pasted text is stored as written, the unsupported number is flagged,
    and no credit is used."""
    path, headers, _, task, user = ready(api, db)
    db.execute(
        "insert into evidence_items (brand_id, source, text) select brand_id, 'user', %s "
        "from tasks where id = %s",
        (FACT, task),
    )
    before = left(db, user)
    reply = api.post(f"{path}/blog/drafts", json={"task_id": task, "title": "Fees", "body": OWN},
                     headers=headers)  # fmt: skip
    assert reply.status_code == 201, reply.text
    draft = reply.json()
    assert draft["body"] == OWN and draft["mode"] == "own"
    checks = api.get(f"{path}/blog/drafts/{draft['id']}/checks", headers=headers).json()
    flagged = [p["text"] for p in checks["passages"] if p["verdict"] == "flagged"]
    assert flagged == ["We filed 4,000 returns last year."]
    assert checks["unsupported"] == 1
    assert left(db, user) == before
    again = api.get(f"{path}/blog/drafts/{draft['id']}", headers=headers).json()
    assert again["body"] == OWN  # Never rewritten.
    assert code(api.post(f"{path}/blog/drafts", json={"task_id": task}, headers=headers)) == (
        409, "draft_exists",
    )  # fmt: skip


def test_an_empty_editor_has_not_been_checked(api: TestClient, db: Connection) -> None:
    path, headers, _, _, _ = ready(api, db)
    draft = api.post(f"{path}/blog/drafts", json={"topic": "My own"}, headers=headers).json()
    checks = api.get(f"{path}/blog/drafts/{draft['id']}/checks", headers=headers).json()
    assert checks["state"] == "not_run" and checks["checks"] == []


def test_discarding_an_unexported_article_refunds_it(api: TestClient, db: Connection) -> None:
    """BR-12: the owner rejects the draft before using it: the credits come back, the text is
    gone, and the topic is open again. A second discard changes nothing."""
    path, headers, task, user, draft = generated(api, db)
    before = left(db, user)
    reply = api.post(f"{path}/blog/drafts/{draft}/discard", headers=headers)
    assert reply.json() == {"draft_id": draft, "refunded": True}
    assert left(db, user) == before + 3
    assert draft_of(db, task) is None
    gone = db.execute("select body from article_drafts where id = %s", (draft,)).fetchone()
    assert gone == ("",)
    assert db.execute("select status from tasks where id = %s", (task,)).fetchone() == ("open",)
    again = api.post(f"{path}/blog/drafts/{draft}/discard", headers=headers)
    assert again.json() == {"draft_id": draft, "refunded": True}  # The same answer, once.
    assert left(db, user) == before + 3


def test_an_exported_article_is_not_refunded(api: TestClient, db: Connection) -> None:
    path, headers, _, user, draft = generated(api, db)
    db.execute(
        "update article_drafts set export_kind = 'copy', exported_at = now() where id = %s",
        (draft,),
    )
    before = left(db, user)
    reply = api.post(f"{path}/blog/drafts/{draft}/discard", headers=headers)
    assert reply.json()["refunded"] is False
    assert left(db, user) == before


def test_free_cannot_write_and_others_cannot_read(api: TestClient, db: Connection) -> None:
    path, headers, _, _, draft = generated(api, db)
    other = login(db)
    other_path = prepare(api, other)
    on_starter(db, other)
    assert code(api.get(f"{other_path}/blog/drafts/{draft}", headers=other)) == (
        404, "draft_not_found",
    )  # fmt: skip
    assert code(api.post(f"{other_path}/blog/drafts/{draft}/discard", headers=other)) == (
        404, "draft_not_found",
    )  # fmt: skip
    free_path, free, _ = setup(api, db)
    assert code(api.post(f"{free_path}/blog/drafts", json={}, headers=free)) == (
        402, "plan_required",
    )  # fmt: skip
    del headers, path


def test_an_own_draft_is_never_refunded(api: TestClient, db: Connection) -> None:
    path, headers, _, task, user = ready(api, db)
    draft = api.post(f"{path}/blog/drafts", json={"task_id": task, "body": OWN},
                     headers=headers).json()  # fmt: skip
    assert db.execute("select status from tasks where id = %s", (task,)).fetchone() == (
        "in_progress",
    )  # fmt: skip
    before = left(db, user)
    reply = api.post(f"{path}/blog/drafts/{draft['id']}/discard", headers=headers)
    assert reply.json()["refunded"] is False and left(db, user) == before


def test_discard_refunds_are_capped(api: TestClient, db: Connection) -> None:
    """D-087: copy the text, discard, get the credits back, again and again would make articles
    free. Only `DISCARD_REFUNDS_PER_30_DAYS` discards a month are refunded."""
    path, headers, task, user, draft = generated(api, db)
    refunds = []
    for attempt in range(DISCARD_REFUNDS_PER_30_DAYS + 1):
        if attempt:
            job = generate(api, path, task, headers, idempotency_key=f"key-10{attempt:02d}")
            assert work(db, job.json()["id"], writer()) == "succeeded"
            found = draft_of(db, task)
            assert found is not None
            draft = str(found["id"])
        reply = api.post(f"{path}/blog/drafts/{draft}/discard", headers=headers)
        refunds.append(reply.json()["refunded"])
    assert refunds == [True] * DISCARD_REFUNDS_PER_30_DAYS + [False]
    del user


def test_discard_works_after_a_downgrade(api: TestClient, db: Connection) -> None:
    path, headers, _, user, draft = generated(api, db)
    db.execute("delete from subscriptions where user_id = %s", (user,))
    assert api.post(f"{path}/blog/drafts/{draft}/discard", headers=headers).status_code == 200


def test_foreign_questions_and_missing_versions_are_refused(
    api: TestClient, db: Connection
) -> None:
    path, headers, _, _, draft = generated(api, db)
    other = login(db)
    prepare(api, other)
    foreign = db.execute(
        "select id from prompts where brand_id <> (select brand_id from article_drafts "
        "where id = %s) limit 1",
        (draft,),
    ).fetchone()
    assert foreign is not None
    created = api.post(f"{path}/blog/drafts", json={"prompt_ids": [str(foreign[0])]},
                       headers=headers)  # fmt: skip
    assert code(created) == (404, "question_not_found")
    restored = api.post(f"{path}/blog/drafts/{draft}/restore", json={"version": 99},
                        headers=headers)  # fmt: skip
    assert code(restored) == (404, "version_not_found")
