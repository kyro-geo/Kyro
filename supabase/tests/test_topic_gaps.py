"""Topic gaps, Optimize routing, shared statuses and section refresh (FR-3.3, FR-3.8, FR-3.9,
BR-34, BR-44, FT-14, FT-35, FT-60, FT-80, FT-81, D-056). Pages and their passage vectors are made
up; every gap must trace back to stored competitor pages."""

from typing import Any
from uuid import UUID

import numpy as np
import psycopg
from conftest import Jobs
from fastapi.testclient import TestClient
from kyro_api.topic_gaps import count_gaps
from seed import insert
from test_brands_api import code, login, prepare
from test_spot_checks import on_starter

Connection = psycopg.Connection[Any]
DIM = 384


def direction(axis: int, wobble: int) -> str:
    """A unit vector near one axis: pages of one topic sit close together."""
    vector = np.zeros(DIM)
    vector[axis] = 1.0
    vector[(axis + 50 + wobble) % DIM] = 0.15
    return str((vector / np.linalg.norm(vector)).tolist())


def page(db: Connection, brand: str, competitor: UUID | None, url: str, axis: int, i: int) -> None:
    found = insert(db, "pages", brand_id=brand, competitor_id=competitor, url=url,
                   title=url.rsplit("/", 1)[-1].replace("-", " ").title(),
                   content_hash=url)  # fmt: skip
    insert(db, "passages", brand_id=brand, page_id=found, stable_id="p1", text=url,
           content_hash=url, embedding=direction(axis, i))  # fmt: skip


def setup(api: TestClient, db: Connection, queue: Jobs) -> tuple[str, dict[str, str], str]:
    headers = login(db)
    on_starter(db, headers)
    path = prepare(api, headers)
    added = api.post(f"{path}/competitors", json={"name": "Rival", "url": "rival.example"},
                     headers=headers)  # fmt: skip
    assert added.status_code == 201, added.text
    brand = path.rsplit("/", 1)[1]
    rival = UUID(added.json()["id"])
    # Their pages: tax filing (axis 0), payroll (axis 1), audits (axis 2). Ours: tax filing only.
    for topic, axis in (("tax-filing", 0), ("payroll-services", 1), ("audit-guide", 2)):
        for i in range(3):
            page(db, brand, rival, f"https://rival.example/{topic}-{i}", axis, i)
    for i in range(2):
        page(db, brand, None, f"https://a.example/tax-filing-{i}", 0, i)
    return path, headers, brand


def test_topics_they_cover_and_you_do_not_are_gaps(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    """FT-60: payroll and audits are gaps; tax filing, which the brand covers, is not."""
    path, headers, brand = setup(api, db, queue)
    assert count_gaps(db, UUID(brand)) == 2
    gaps = api.get(f"{path}/topic-gaps", headers=headers).json()
    assert gaps["state"] == "counted" and (gaps["own_pages"], gaps["competitor_pages"]) == (2, 9)
    pages = sorted(url for gap in gaps["gaps"] for url in gap["pages"])
    assert all("payroll" in url or "audit" in url for url in pages) and len(pages) == 6
    assert {tuple(gap["competitors"]) for gap in gaps["gaps"]} == {("Rival",)}
    assert all(gap["coverage"] == "none" and gap["status"] is None for gap in gaps["gaps"])
    # Counting again gives the same rows.
    assert count_gaps(db, UUID(brand)) == 2


def test_a_paused_competitor_has_no_gaps_until_it_returns(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    path, headers, brand = setup(api, db, queue)
    count_gaps(db, UUID(brand))
    for status, shown in (("paused", 0), ("active", 2)):
        db.execute("update competitors set status = %s where brand_id = %s", (status, brand))
        assert len(api.get(f"{path}/topic-gaps", headers=headers).json()["gaps"]) == shown


def test_too_few_pages_is_said_not_guessed(api: TestClient, db: Connection, queue: Jobs) -> None:
    headers = login(db)
    on_starter(db, headers)
    path = prepare(api, headers)
    assert api.get(f"{path}/topic-gaps", headers=headers).json()["state"] == "not_counted"
    count_gaps(db, UUID(path.rsplit("/", 1)[1]))
    gaps = api.get(f"{path}/topic-gaps", headers=headers).json()
    assert (gaps["state"], gaps["gaps"]) == ("too_few_pages", [])


def test_free_cannot_see_topic_gaps(api: TestClient, db: Connection) -> None:
    headers = login(db)
    path = prepare(api, headers)
    assert code(api.get(f"{path}/topic-gaps", headers=headers))[0] == 402


def test_optimize_routes_to_blog_writer_and_statuses_are_shared(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    """FT-35, FT-80, FT-81, FT-14, BR-34."""
    path, headers, brand = setup(api, db, queue)
    count_gaps(db, UUID(brand))
    gap = api.get(f"{path}/topic-gaps", headers=headers).json()["gaps"][0]
    routed = api.post(f"{path}/topic-gaps/{gap['id']}/optimize", headers=headers)
    assert routed.status_code == 200, routed.text
    body = routed.json()
    assert body["module"] == "blog_writer" and body["status"] == "in_progress"
    assert body["target"].startswith("/blog-writer?topic=")
    # Pressing again returns the same task, with one event.
    again = api.post(f"{path}/topic-gaps/{gap['id']}/optimize", headers=headers).json()
    assert again["task_id"] == body["task_id"]
    events = db.execute(
        "select from_status, to_status, actor from task_events where task_id = %s",
        (body["task_id"],),
    ).fetchall()
    assert events == [(None, "in_progress", "user")]
    # The status survives a recount, matched by topic.
    count_gaps(db, UUID(brand))
    shown = {g["topic"]: g for g in api.get(f"{path}/topic-gaps", headers=headers).json()["gaps"]}
    assert shown[gap["topic"]]["status"] == "in_progress"
    done = api.patch(f"{path}/tasks/{body['task_id']}", json={"status": "done"}, headers=headers)
    assert done.status_code == 200, done.text
    shown = {g["topic"]: g for g in api.get(f"{path}/topic-gaps", headers=headers).json()["gaps"]}
    assert shown[gap["topic"]]["status"] == "done"
    db.execute("update tasks set status = 'verified' where id = %s", (body["task_id"],))
    refused = api.patch(f"{path}/tasks/{body['task_id']}", json={"status": "open"},
                        headers=headers)  # fmt: skip
    assert code(refused) == (409, "already_verified")
    verified = api.patch(f"{path}/tasks/{body['task_id']}", json={"status": "verified"},
                         headers=headers)  # fmt: skip
    assert verified.status_code == 422


def test_another_accounts_gap_and_task_are_not_found(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    path, headers, brand = setup(api, db, queue)
    count_gaps(db, UUID(brand))
    gap = api.get(f"{path}/topic-gaps", headers=headers).json()["gaps"][0]
    task = api.post(f"{path}/topic-gaps/{gap['id']}/optimize", headers=headers).json()["task_id"]
    other = login(db)
    on_starter(db, other)
    theirs = prepare(api, other)
    assert code(api.post(f"{theirs}/topic-gaps/{gap['id']}/optimize", headers=other))[0] == 404
    patched = api.patch(f"{theirs}/tasks/{task}", json={"status": "done"}, headers=other)
    assert code(patched)[0] == 404


def test_refresh_is_capped_at_two_a_day_per_section(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    """FR-3.9, BR-44."""
    path, headers, _ = setup(api, db, queue)
    queue.sent.clear()

    def refresh(section: str, key: str) -> Any:
        body = {"section": section, "idempotency_key": key}
        return api.post(f"{path}/competitors/refresh", json=body, headers=headers)

    assert refresh("share_of_voice", "key-0001").status_code == 202
    assert refresh("share_of_voice", "key-0001").status_code == 202  # A retry counts once.
    assert refresh("share_of_voice", "key-0002").status_code == 202
    assert code(refresh("share_of_voice", "key-0003"))[0] == 429
    assert refresh("topic_gaps", "key-0004").status_code == 202  # Another section has its own.
    assert [job for job, _ in queue.sent] == [
        "kyro.share_of_voice",
        "kyro.share_of_voice",
        "kyro.share_of_voice",
        "kyro.topic_gaps",
    ]
    queue.sent.clear()
    # The site is still being read from when it was added: nothing new starts, nothing counts.
    for key in ("key-0005", "key-0006", "key-0007"):
        assert refresh("competitors", key).status_code == 202
    assert queue.sent == []
    db.execute("update crawls set status = 'succeeded' where competitor_id is not null")
    assert refresh("competitors", "key-0008").status_code == 202
    assert [job for job, _ in queue.sent] == ["kyro.crawl"]


def test_a_refresh_that_could_not_start_does_not_count(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    path, headers, _ = setup(api, db, queue)
    queue.down = True
    body = {"section": "topic_gaps", "idempotency_key": "down-0001"}
    assert code(api.post(f"{path}/competitors/refresh", json=body, headers=headers))[0] == 503
    queue.down = False
    for key in ("down-0002", "down-0003"):
        body["idempotency_key"] = key
        assert (
            api.post(f"{path}/competitors/refresh", json=body, headers=headers).status_code == 202
        )
