"""The evidence store and the context pack on a real database (FR-4.11, FR-4.12, API-26, FT-27,
FT-29, FT-83). Pages, vectors and facts are made up."""

from typing import Any
from uuid import UUID

import psycopg
from fastapi.testclient import TestClient
from kyro_api.improve.evidence import refresh_crawled_facts
from kyro_api.improve.pack import build_pack
from kyro_api.improve.store import diagnose_brand
from seed import insert
from test_brands_api import code, login, prepare
from test_improve_diagnosis import Embed, answered, axis, site
from test_spot_checks import on_starter

Connection = psycopg.Connection[Any]


def setup(api: TestClient, db: Connection, *, starter: bool = True) -> tuple[str, dict, str]:  # type: ignore[type-arg]
    headers = login(db)
    if starter:
        on_starter(db, headers)
    path = prepare(api, headers)
    return path, headers, path.rsplit("/", 1)[1]


def facts(db: Connection, brand: str) -> list[tuple[str, str, bool, bool]]:
    return db.execute(
        "select source, text, deleted_at is not null, gone_at is not null from evidence_items "
        "where brand_id = %s order by text",
        (brand,),
    ).fetchall()


def test_facts_from_pages_and_a_deleted_one_never_comes_back(
    api: TestClient, db: Connection
) -> None:
    """A crawled fact shows its page; a fact the owner deleted stays deleted after the next
    crawl; a fact no longer on the page is set aside."""
    path, headers, brand = setup(api, db)
    _, pages = site(db, brand)
    db.execute(
        "update passages set text = %s where page_id = %s",
        ("Audits take 3 weeks. Fees start at Rs 25,000 per year.", pages[0]),
    )
    assert refresh_crawled_facts(db, UUID(brand)) == 2
    listed = api.get(f"{path}/evidence", headers=headers).json()
    assert {(f["source"], f["url"]) for f in listed} == {
        ("crawled", "https://shop.example.com/audit")
    }
    fee = next(f for f in listed if "Rs 25,000" in f["text"])
    assert api.delete(f"{path}/evidence/{fee['id']}", headers=headers).status_code == 204
    assert refresh_crawled_facts(db, UUID(brand)) == 2
    assert [f["text"] for f in api.get(f"{path}/evidence", headers=headers).json()] == [
        "Audits take 3 weeks."
    ]
    db.execute("update passages set text = 'Nothing here.' where page_id = %s", (pages[0],))
    refresh_crawled_facts(db, UUID(brand))
    assert api.get(f"{path}/evidence", headers=headers).json() == []
    assert sorted(f[2:] for f in facts(db, brand)) == [(False, True), (True, False)]


def test_add_edit_and_delete_facts(api: TestClient, db: Connection) -> None:
    """FT-29: a fact is stored with its source; an external fact needs its address; an edit
    replaces the old wording."""
    path, headers, _ = setup(api, db)
    add = f"{path}/evidence"
    mine = api.post(add, json={"text": "Founded in 1998 in Gulberg III."}, headers=headers)
    assert mine.status_code == 201 and mine.json()["source"] == "user"
    assert code(api.post(add, json={"text": "founded in 1998, in Gulberg III"},
                         headers=headers)) == (409, "fact_exists")  # fmt: skip
    bare = api.post(add, json={"text": "ICAP lists us", "source": "external"}, headers=headers)
    assert bare.status_code == 422
    unsafe = {"text": "ICAP lists us", "source": "external", "url": "javascript:alert(1)"}
    assert api.post(add, json=unsafe, headers=headers).status_code == 422
    listed = {"text": "ICAP lists us", "source": "external", "url": "https://icap.org.pk/firms"}
    external = api.post(add, json=listed, headers=headers)
    assert external.status_code == 201 and external.json()["url"] == "https://icap.org.pk/firms"
    edited = api.patch(f"{add}/{mine.json()['id']}", json={"text": "Founded in 1999."},
                       headers=headers)  # fmt: skip
    assert edited.status_code == 200
    texts = {f["text"] for f in api.get(add, headers=headers).json()}
    assert texts == {"Founded in 1999.", "ICAP lists us"}
    assert api.delete(f"{add}/{mine.json()['id']}", headers=headers).status_code == 404


def test_free_views_the_list_but_cannot_change_it(api: TestClient, db: Connection) -> None:
    path, headers, _ = setup(api, db, starter=False)
    assert api.get(f"{path}/evidence", headers=headers).status_code == 200
    refused = api.post(f"{path}/evidence", json={"text": "Founded 1998."}, headers=headers)
    assert code(refused) == (402, "plan_required")


def test_the_context_pack_holds_only_allowed_evidence(api: TestClient, db: Connection) -> None:
    """FT-27 and FT-83: the target passage, the page's questions, the competitor passage that
    answers them, and live facts only; a fact deleted before the pack is absent."""
    path, headers, brand = setup(api, db)
    _, pages = site(db, brand)
    for i in range(3):
        answered(db, brand, f"question {i}", named=False)
    rival = db.execute("select id from competitors where brand_id = %s", (brand,)).fetchone()
    assert rival is not None
    their = insert(db, "pages", brand_id=brand, competitor_id=rival[0],
                   url="https://rival.example/audit", title="Audit")  # fmt: skip
    insert(db, "passages", brand_id=brand, page_id=their, stable_id="r1",
           text="Rival audits in 2 weeks.", content_hash="r1", embedding=str(axis(0)))  # fmt: skip
    insert(db, "passages", brand_id=brand, page_id=their, stable_id="r2",
           text="Unrelated.", content_hash="r2", embedding=str(axis(200)))  # fmt: skip
    diagnose_brand(db, UUID(brand), Embed)
    kept = api.post(f"{path}/evidence", json={"text": "Fees from Rs 9,000."}, headers=headers)
    gone = api.post(f"{path}/evidence", json={"text": "Open on Sundays."}, headers=headers)
    api.delete(f"{path}/evidence/{gone.json()['id']}", headers=headers)
    task = db.execute(
        "select id from tasks where dedupe_key = %s", (f"page:{pages[0]}",)
    ).fetchone()
    assert task is not None
    pack = build_pack(db, task[0], Embed)
    assert pack.page_id == pages[0] and pack.target.text == "Hi."
    assert pack.prompts[0] == "question 0"
    assert [(c.url, c.text) for c in pack.competitors] == [
        ("https://rival.example/audit", "Rival audits in 2 weeks.")
    ]
    assert pack.named_instead == ["Rival"]
    assert [e.text for e in pack.evidence] == ["Fees from Rs 9,000."]
    assert str(kept.json()["id"]) in pack.render()
    assert "Open on Sundays" not in pack.render()
