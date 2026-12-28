"""Your competitors (FR-3.1, BR-4, BR-6, FT-58, BR-T04): chips, suggestions from stored answers,
the plan's limit on the server, and a competitor crawl kept apart from the brand's pages."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import psycopg
from conftest import Jobs
from fastapi.testclient import TestClient
from kyro_api.crawler.crawl import CrawledPage, Report
from kyro_api.crawler.extract import extract
from kyro_api.crawler.progress import Tell
from kyro_api.db import ACT_AS_USER
from kyro_api.pipeline import crawl
from seed import insert
from test_brands_api import code, login, prepare
from test_spot_checks import on_starter

Connection = psycopg.Connection[Any]


def add(api: TestClient, path: str, headers: dict[str, str], name: str, url: str) -> Any:
    return api.post(f"{path}/competitors", json={"name": name, "url": url}, headers=headers)


def answer(db: Connection, brand: str, *names: str, branded: bool = False) -> UUID:
    """A first weekly answer of this week that named these businesses."""
    today = datetime.now(UTC).date()
    week = today - timedelta(days=today.weekday())
    prompt = insert(
        db, "prompts", brand_id=brand, text=f"question {names} {branded}",
        normalized_text=f"question {names} {branded}", is_branded=branded, source="user",
        status="active", activated_at="2026-12-01",
    )  # fmt: skip
    db.execute("update engines set enabled = true where id = 'chatgpt'")
    run = insert(
        db, "probe_runs", brand_id=brand, prompt_id=prompt, engine="chatgpt", week=week,
        status="succeeded", model_id="m", answer_text=" ".join(names) or "none",
        answered_at="2026-12-01", parsed_at="2026-12-01", parser_version="v1",
    )  # fmt: skip
    for rank, name in enumerate(names, 1):
        insert(db, "mentions", brand_id=brand, run_id=run, name=name, rank=rank)
    return run


def test_free_keeps_suggestions_but_cannot_track(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    headers = login(db)
    path = prepare(api, headers)
    listed = api.get(f"{path}/competitors", headers=headers).json()
    assert (listed["competitors"], listed["limit"]) == ([], 0)
    response = add(api, path, headers, "Rival Dental", "rival.example")
    assert code(response) == (402, "competitor_limit")
    assert response.json()["detail"]["required_plan"] == "starter"


def test_starter_tracks_two_and_the_third_is_refused(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    """BR-T04, FR-3.1 acceptance."""
    headers = login(db)
    on_starter(db, headers)
    path = prepare(api, headers)
    queue.sent.clear()
    first = add(api, path, headers, "Rival Dental", "https://www.rival.example/about")
    assert first.status_code == 201, first.text
    assert (first.json()["domain"], first.json()["crawl"]["status"]) == ("rival.example", "queued")
    # Its site is read, and Share of Voice counts it in the stored answers (D-055).
    brand = path.rsplit("/", 1)[1]
    assert queue.sent == [("kyro.crawl", queue.sent[0][1]), ("kyro.share_of_voice", brand)]
    # The same address again is the same competitor, and is not read twice.
    again = add(api, path, headers, "Rival Dental", "rival.example")
    assert (again.status_code, again.json()["id"]) == (201, first.json()["id"])
    assert len(queue.sent) == 2
    assert add(api, path, headers, "Second Clinic", "second.example").status_code == 201
    third = add(api, path, headers, "Third Clinic", "third.example")
    assert code(third) == (402, "competitor_limit")
    assert third.json()["detail"]["required_plan"] == "pro"
    # Removing one makes room, and adding it again keeps its row and history.
    gone = api.delete(f"{path}/competitors/{first.json()['id']}", headers=headers)
    assert gone.status_code == 204
    assert add(api, path, headers, "Third Clinic", "third.example").status_code == 201
    assert code(add(api, path, headers, "Rival Dental", "rival.example")) == (
        402,
        "competitor_limit",
    )
    names = [
        c["name"] for c in api.get(f"{path}/competitors", headers=headers).json()["competitors"]
    ]
    assert names == ["Second Clinic", "Third Clinic"]


def test_addresses_that_cannot_be_competitors(api: TestClient, db: Connection, queue: Jobs) -> None:
    headers = login(db)
    on_starter(db, headers)
    path = prepare(api, headers)
    assert code(add(api, path, headers, "Me", "shop.example.com")) == (400, "own_site")
    assert code(add(api, path, headers, "Local", "http://127.0.0.1/")) == (400, "invalid_url")
    other = prepare(api, login(db))
    assert code(add(api, other, headers, "Rival", "rival.example")) == (404, "brand_not_found")


def test_suggestions_are_brands_named_in_answers(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    """FT-58: a brand is a chip; a directory is not (it belongs in Off-Site)."""
    headers = login(db)
    on_starter(db, headers)
    path = prepare(api, headers)
    brand = path.rsplit("/", 1)[1]
    answer(db, brand, "Smile Clinic", "Google Maps", "Example Dental")
    answer(db, brand, "Smile Clinic", "Tooth Studio")
    answer(db, brand, "Branded Only", branded=True)
    listed = api.get(f"{path}/competitors", headers=headers).json()
    assert listed["suggestions"] == [
        {"name": "Smile Clinic", "answers": 2},
        {"name": "Tooth Studio", "answers": 1},
    ]
    assert listed["answers"] == 2  # Branded questions are left out (D-009).

    rejected = api.post(
        f"{path}/competitor-suggestions/reject", json={"name": "tooth studio"}, headers=headers
    )
    assert rejected.status_code == 204
    accepted = api.post(
        f"{path}/competitors",
        json={"name": "Smile Clinic", "url": "smile.example", "source": "suggested"},
        headers=headers,
    )
    assert accepted.json()["source"] == "suggested"
    listed = api.get(f"{path}/competitors", headers=headers).json()
    assert listed["suggestions"] == []


def test_a_competitor_site_is_read_apart_from_the_brand(
    api: TestClient, db: Connection, queue: Jobs
) -> None:
    headers = login(db)
    on_starter(db, headers)
    path = prepare(api, headers)
    queue.sent.clear()
    added = add(api, path, headers, "Rival Dental", "rival.example").json()
    crawl_id = UUID(queue.sent[0][1])

    def read(domain: str, limit: int, _: Tell) -> Report:
        assert (domain, limit) == ("rival.example", 50)  # Starter reads 50 pages.
        html = b"<html><head><title>Rival</title></head><body><h1>Implants</h1></body></html>"
        return Report(
            site=domain,
            pages=[CrawledPage(extract(f"https://{domain}/", html, "text/html"), 200, 0)],
        )

    crawl(db, crawl_id, lambda: lambda texts: [[1.0] + [0.0] * 383 for _ in texts], read)
    chip = api.get(f"{path}/competitors", headers=headers).json()["competitors"][0]
    assert (chip["crawl"]["status"], chip["crawl"]["pages_read"]) == ("succeeded", 1)
    rows = db.execute(
        "select competitor_id from pages where brand_id = %s", (path.rsplit("/", 1)[1],)
    ).fetchall()
    assert rows == [(UUID(added["id"]),)]
    # The brand's profile and readiness are not touched by a competitor's site.
    brand = api.get(path, headers=headers).json()
    assert brand["name"] == "Example Dental"
    assert queue.sent[0] == ("kyro.crawl", str(crawl_id))


def test_customers_cannot_pass_the_limit_with_their_own_rights(
    connection: Connection, account: Any
) -> None:
    connection.execute(ACT_AS_USER, {"user_id": str(account.user_id)})
    try:
        connection.execute(
            "insert into competitors (brand_id, domain) values (%s, 'more.example')",
            (account.brand_id,),
        )
    except psycopg.errors.InsufficientPrivilege:
        return
    raise AssertionError("a customer added a competitor past the API")
