"""Blog Writer's topics table and free brief on a real database (FR-5.1, FR-5.2, FT-39, FT-64,
FT-65, D-086). Nothing here spends a credit or calls a model."""

from typing import Any
from uuid import UUID

import psycopg
from fastapi.testclient import TestClient
from kyro_api.improve.store import diagnose_brand
from psycopg.types.json import Jsonb
from seed import insert
from test_brands_api import code, login, prepare
from test_credits import left
from test_generation import user_of
from test_improve_diagnosis import Embed, answered, site

Connection = psycopg.Connection[Any]


def setup(api: TestClient, db: Connection) -> tuple[str, dict[str, str], str]:
    headers = login(db)
    path = prepare(api, headers)
    return path, headers, path.rsplit("/", 1)[1]


def lost_topic(db: Connection, brand: str, question: str = "question 9") -> tuple[UUID, str]:
    """A lost question that no page covers: diagnosis makes it a Blog Writer task."""
    site(db, brand)
    prompt, _ = answered(db, brand, question, named=False)
    diagnose_brand(db, UUID(brand), Embed)
    row = db.execute(
        "select id from tasks where brand_id = %s and dedupe_key = %s", (brand, f"prompt:{prompt}")
    ).fetchone()
    assert row is not None
    return prompt, str(row[0])


def test_lost_questions_without_a_page_are_topics(api: TestClient, db: Connection) -> None:
    """FT-39: only questions the brand lost, where a competitor appeared and no page covers
    it, are listed, with who was named instead. Free sees them, view only."""
    path, headers, brand = setup(api, db)
    prompt, task = lost_topic(db, brand)
    answered(db, brand, "question 1", named=True)  # Named: no topic.
    diagnose_brand(db, UUID(brand), Embed)
    reply = api.get(f"{path}/blog/topics", headers=headers)
    assert reply.status_code == 200, reply.text
    body = reply.json()
    assert [t["task_id"] for t in body["topics"]] == [task]
    topic = body["topics"][0]
    assert topic["topic"] == "question 9"
    assert topic["source"] == "prompt"
    assert topic["competitors"] == ["Rival"]
    assert topic["status"] == "open" and topic["draft_id"] is None
    assert body["data_as_of"] is not None
    del prompt


def test_an_empty_brand_has_no_topics(api: TestClient, db: Connection) -> None:
    path, headers, _ = setup(api, db)
    reply = api.get(f"{path}/blog/topics", headers=headers)
    assert reply.json() == {"topics": [], "data_as_of": None}


def test_a_keyword_at_15_goes_to_improve_pages(api: TestClient, db: Connection) -> None:
    """FT-64: a task of Improve Pages, such as a keyword ranking about #15, is never listed."""
    path, headers, brand = setup(api, db)
    insert(db, "tasks", brand_id=brand, module="improve_pages", source="keyword",
           title="Improve the page for audit fees", priority="medium", dedupe_key="kw:audit",
           why=Jsonb(["Ranks #15 for audit fees."]))  # fmt: skip
    reply = api.get(f"{path}/blog/topics", headers=headers)
    assert reply.json()["topics"] == []


def test_topic_gaps_name_the_competitors_that_cover_them(api: TestClient, db: Connection) -> None:
    path, headers, brand = setup(api, db)
    _, pages = site(db, brand)
    rival = insert(db, "competitors", brand_id=brand, domain="rival.example", name="Rival")
    rival_page = insert(db, "pages", brand_id=brand, competitor_id=rival, depth=0,
                        url="https://rival.example/fees", title="Fees")  # fmt: skip
    insert(db, "topic_gaps", brand_id=brand, topic="Audit fees", dedupe_key="gap:fees",
           competitor_ids=[rival], page_ids=[rival_page], nearest_page_id=pages[0],
           similarity=0.5, coverage="partial")  # fmt: skip
    task = insert(db, "tasks", brand_id=brand, module="blog_writer", source="topic",
                  title="Audit fees", priority="medium", dedupe_key="gap:fees",
                  status="in_progress", why=Jsonb(["Covered by a competitor page."]))  # fmt: skip
    topics = api.get(f"{path}/blog/topics", headers=headers).json()["topics"]
    assert [(t["topic"], t["source"], t["competitors"]) for t in topics] == [
        ("Audit fees", "topic", ["Rival"])
    ]
    brief = api.get(f"{path}/blog/topics/{task}/brief", headers=headers).json()
    # The brand's nearest page covers it in part: improve it instead of writing a duplicate.
    assert brief["existing_page"]["page_id"] == str(pages[0])
    assert brief["existing_page"]["coverage"] == "partial"


def test_the_brief_is_free_and_reads_its_costs(api: TestClient, db: Connection) -> None:
    """FT-65: opening a topic's brief spends no credit; the costs come from the configuration;
    the task's own question is a target prompt, with related questions."""
    path, headers, brand = setup(api, db)
    prompt, task = lost_topic(db, brand, "audit fees lahore 9")
    related, _ = answered(db, brand, "audit fees for companies 8", named=False)
    answered(db, brand, "payroll software 7", named=False)
    user = user_of(db, brand)
    before = left(db, user)
    reply = api.get(f"{path}/blog/topics/{task}/brief", headers=headers)
    assert reply.status_code == 200, reply.text
    brief = reply.json()
    assert left(db, user) == before
    assert brief["costs"] == {"article": 3, "article_refresh": 3, "suggest_metadata": 1}
    assert [p["id"] for p in brief["prompts"]] == [str(prompt), str(related)]
    assert all(p["selected"] for p in brief["prompts"])
    assert brief["existing_page"] is None
    assert brief["languages"] == ["en", "ur-Latn", "ur"]
    assert brief["competitors"] == ["Rival"]
    db.execute("update credit_costs set credits = 4 where action = 'article'")
    try:
        again = api.get(f"{path}/blog/topics/{task}/brief", headers=headers).json()
        assert again["costs"]["article"] == 4  # Never written into the code.
    finally:
        db.execute("update credit_costs set credits = 3 where action = 'article'")


def test_a_covered_question_offers_improve_pages(api: TestClient, db: Connection) -> None:
    """FR-5.2: when a page now covers the topic, the brief offers Improve Pages first."""
    path, headers, brand = setup(api, db)
    prompt, task = lost_topic(db, brand)
    page = db.execute(
        "select id from pages where brand_id = %s order by url limit 1", (brand,)
    ).fetchone()
    assert page is not None
    db.execute(
        "update prompt_coverage set page_id = %s, similarity = 0.9 where prompt_id = %s",
        (page[0], prompt),
    )
    brief = api.get(f"{path}/blog/topics/{task}/brief", headers=headers).json()
    assert brief["existing_page"]["page_id"] == str(page[0])
    assert brief["existing_page"]["coverage"] == "covers"


def test_another_account_cannot_read_a_topic(api: TestClient, db: Connection) -> None:
    path, _, brand = setup(api, db)
    _, task = lost_topic(db, brand)
    other = login(db)
    other_path = prepare(api, other)
    assert code(api.get(f"{path}/blog/topics", headers=other)) == (404, "brand_not_found")
    reply = api.get(f"{other_path}/blog/topics/{task}/brief", headers=other)
    assert code(reply) == (404, "topic_not_found")
