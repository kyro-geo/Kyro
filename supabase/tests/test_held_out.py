"""Held-out assignment when a change set is made (FR-8.8, BR-36, D-071). Nothing is called."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import psycopg
from fastapi.testclient import TestClient
from kyro_api.held_out import MAX_PAGES, assign
from seed import create_user, insert
from test_export import accepted_job
from test_generation import forget_calls, settings  # noqa: F401  (fixtures)
from test_improve_diagnosis import axis

Connection = psycopg.Connection[Any]


def brand_with_pages(
    db: Connection, questions: list[int]
) -> tuple[UUID, list[UUID], list[list[UUID]]]:
    """A brand whose page i answers `questions[i]` tracked questions. Page i points along a
    direction that moves away from page 0 as i grows, so similarity falls with i."""
    user = create_user(db)
    brand = insert(db, "brands", user_id=user, domain="shop.example")
    crawl = insert(db, "crawls", brand_id=brand, trigger="setup", page_limit=10)
    pages, prompts = [], []
    for i, count in enumerate(questions):
        vector = [a + b * i / 10 for a, b in zip(axis(0), axis(1), strict=True)]
        page = insert(db, "pages", brand_id=brand, last_crawl_id=crawl,
                      url=f"https://shop.example/{i}", title=f"Page {i}", text="Text.",
                      embedding=str(vector))  # fmt: skip
        mine = []
        for j in range(count):
            text = f"question {i}-{j}"
            prompt = insert(db, "prompts", brand_id=brand, text=text, normalized_text=text,
                            is_branded=False, source="user", status="active",
                            activated_at=datetime.now(UTC))  # fmt: skip
            insert(db, "prompt_coverage", brand_id=brand, prompt_id=prompt, page_id=page,
                   similarity=0.8, lost=True)  # fmt: skip
            mine.append(prompt)
        pages.append(page)
        prompts.append(mine)
    return brand, pages, prompts


def change(db: Connection, brand: UUID, page: UUID, **values: object) -> UUID:
    return insert(db, "change_sets", brand_id=brand, page_id=page, **values)


def groups(db: Connection, change_set: UUID) -> list[tuple[Any, ...]]:
    return db.execute(
        "select role, page_id, cardinality(prompt_ids) from holdout_groups "
        "where change_set_id = %s order by role, similarity desc nulls last",
        (change_set,),
    ).fetchall()


def test_most_similar_pages_until_the_groups_match(db: Connection) -> None:
    brand, pages, prompts = brand_with_pages(db, [3, 1, 1, 2, 4, 0])
    made = change(db, brand, pages[0])
    assert assign(db, brand, made) == 3
    found = groups(db, made)
    assert found[0] == ("changed", pages[0], 3)
    # Pages 1, 2 and 3, most similar first, until 4 >= 3 held-out questions. Page 5 has none.
    assert [(page, n) for _, page, n in found[1:]] == [(pages[1], 1), (pages[2], 1), (pages[3], 2)]
    frozen = db.execute("select prompt_ids from holdout_groups where change_set_id = %s and "
                        "role = 'changed'", (made,)).fetchone()  # fmt: skip
    assert frozen is not None and sorted(frozen[0]) == sorted(prompts[0])


def test_assignment_is_made_once_and_frozen(db: Connection) -> None:
    brand, pages, _ = brand_with_pages(db, [2, 2, 2])
    made = change(db, brand, pages[0])
    assert assign(db, brand, made) == 1
    db.execute("delete from prompt_coverage where page_id = %s", (pages[1],))
    assert assign(db, brand, made) == 1  # Not re-assigned when coverage moves.
    assert groups(db, made)[1] == ("held_out", pages[1], 2)


def test_recently_changed_pages_are_not_held_out(db: Connection) -> None:
    brand, pages, _ = brand_with_pages(db, [2, 2, 2, 2])
    change(db, brand, pages[1], export_kind="copy", exported_at=datetime.now(UTC))
    change(db, brand, pages[2])  # Made, not yet exported: about to change.
    change(db, brand, pages[3], export_kind="copy",
           exported_at=datetime.now(UTC) - timedelta(weeks=20))  # fmt: skip
    made = change(db, brand, pages[0])
    assert assign(db, brand, made) == 1
    assert groups(db, made)[1][1] == pages[3]  # Quiet for 20 weeks: unchanged again.


def test_without_similar_pages_it_is_before_and_after_only(db: Connection) -> None:
    brand, pages, _ = brand_with_pages(db, [2, 0])
    db.execute("update pages set gone_at = now() where id = %s", (pages[1],))
    made = change(db, brand, pages[0])
    assert assign(db, brand, made) == 0
    assert groups(db, made) == [("changed", pages[0], 2)]


def test_at_most_three_held_out_pages(db: Connection) -> None:
    brand, pages, _ = brand_with_pages(db, [9, 1, 1, 1, 1, 1])
    made = change(db, brand, pages[0])
    assert assign(db, brand, made) == MAX_PAGES


def test_a_new_change_set_is_assigned(api: TestClient, db: Connection) -> None:
    path, headers, job = accepted_job(api, db)
    made = api.post(f"{path}/opt-jobs/{job}/change-set", headers=headers).json()["id"]
    rows = groups(db, UUID(made))
    assert rows and rows[0][0] == "changed" and rows[0][2] >= 1
    again = api.post(f"{path}/opt-jobs/{job}/change-set", headers=headers).json()["id"]
    assert again == made and len(groups(db, UUID(made))) == len(rows)
