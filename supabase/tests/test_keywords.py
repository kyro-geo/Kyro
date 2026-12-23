"""Keyword tables: the 7-day fetch through the spend guard, opportunities, keyword improvement from
Search Console, the plan's row limit and Optimize (FR-3.6, FR-3.7, FR-3.8, FT-79, D-094, D-095).

No paid call is made: DataForSEO answers through a mock transport with its documented reply.
"""

import json
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

import httpx2
import psycopg
import pytest
from fastapi.testclient import TestClient
from keyword_samples import ranked_reply
from kyro_api.keywords import store
from kyro_api.keywords.providers import DataForSEO
from kyro_api.measure.spend import SpendGuard
from kyro_api.settings import Settings
from seed import insert
from test_agency import agency

Connection = psycopg.Connection[Any]
NOW = datetime(2026, 12, 21, 9, tzinfo=UTC)


def provider(replies: list[dict[str, Any]], seen: list[str]) -> DataForSEO:
    def answer(request: httpx2.Request) -> httpx2.Response:
        seen.append(json.loads(request.content)[0]["target"])
        return httpx2.Response(200, json=replies[min(len(seen), len(replies)) - 1])

    return DataForSEO("login", "password", rows=10, transport=httpx2.MockTransport(answer))


def brand(db: Connection, user: UUID, country: str = "PK") -> UUID:
    return insert(
        db, "brands", user_id=user, domain=f"own-{uuid4().hex[:8]}.example", name="Own Firm",
        country=country, status="active",
    )  # fmt: skip


def rival(db: Connection, brand_id: UUID, name: str = "Rival") -> UUID:
    return insert(
        db, "competitors", brand_id=brand_id, domain=f"{name.lower()}-{uuid4().hex[:6]}.example",
        name=name,
    )  # fmt: skip


def rank(
    db: Connection, brand_id: UUID, keyword: str, position: int, volume: int | None = 100,
    competitor: UUID | None = None,
) -> None:  # fmt: skip
    domain = "own.example" if competitor is None else f"c-{competitor.hex[:8]}.example"
    insert(
        db, "keyword_ranks", brand_id=brand_id, domain=domain, competitor_id=competitor,
        keyword=keyword, volume=volume, intent="commercial", position=position,
    )  # fmt: skip


def guard(db: Connection) -> SpendGuard:
    return SpendGuard(db, Decimal(100), Decimal(100))


@pytest.fixture(autouse=True)
def forget_calls(db: Connection) -> Iterator[None]:
    """The log of paid calls outlives the test's users; other tests count the whole log."""
    yield
    db.execute("delete from llm_calls where purpose = 'keywords'")


@pytest.fixture
def keyed(settings: Settings) -> Settings:
    settings.dataforseo_enabled = True
    return settings


# Fetching ------------------------------------------------------------------------------------


def test_fetch_stores_estimates_logs_the_cost_and_waits_seven_days(db: Connection) -> None:
    user, _ = agency(db, "pro")
    own = brand(db, user)
    competitor = rival(db, own)
    seen: list[str] = []
    found = provider([ranked_reply()], seen)

    assert store.fetch_brand(db, found, guard(db), own, now=NOW) == 2
    assert len(seen) == 2  # The brand's domain and the competitor's.
    rows = db.execute(
        "select count(*), count(*) filter (where competitor_id = %s) from keyword_ranks "
        "where brand_id = %s",
        (competitor, own),
    ).fetchone()
    assert rows == (6, 3)
    logged = db.execute(
        "select count(*), sum(cost_usd) from llm_calls where brand_id = %s "
        "and provider = 'dataforseo' and purpose = 'keywords'",
        (own,),
    ).fetchone()
    assert logged is not None and logged[0] == 2 and logged[1] == Decimal("0.02472")

    # Within 7 days nothing is fetched again; after them, every domain is.
    assert store.fetch_brand(db, found, guard(db), own, now=NOW + timedelta(days=6)) == 0
    assert store.fetch_brand(db, found, guard(db), own, now=NOW + timedelta(days=7)) == 2
    assert len(seen) == 4


def test_a_failed_fetch_keeps_old_rows_and_is_tried_the_next_day(db: Connection) -> None:
    user, _ = agency(db, "pro")
    own = brand(db, user)
    seen: list[str] = []
    store.fetch_brand(db, provider([ranked_reply()], seen), guard(db), own, now=NOW)
    refused = ranked_reply(tasks=[{"status_code": 40501, "status_message": "Invalid field."}])
    later = NOW + timedelta(days=8)
    failing = provider([refused], [])

    assert store.fetch_brand(db, failing, guard(db), own, now=later) == 0
    kept = db.execute("select count(*) from keyword_ranks where brand_id = %s", (own,)).fetchone()
    assert kept == (3,)
    status = db.execute(
        "select status, error_code from keyword_fetches where brand_id = %s", (own,)
    ).fetchone()
    assert status == ("failed", "provider_refused_request")
    assert store.targets(db, own, later + timedelta(hours=12)) == []
    assert len(store.targets(db, own, later + timedelta(days=1))) == 1


def test_free_brands_and_uncovered_countries_are_never_fetched(db: Connection) -> None:
    free, _ = agency(db, "free")
    paid, _ = agency(db, "starter")
    free_brand = brand(db, free)
    covered = brand(db, paid)
    elsewhere = brand(db, paid, country="NG")

    due = store.due_brands(db, NOW)
    assert covered in due
    assert free_brand not in due
    assert elsewhere not in due
    assert store.fetch_brand(db, provider([ranked_reply()], []), guard(db), elsewhere) == 0


# Reading -------------------------------------------------------------------------------------


def test_opportunities_are_competitor_top_20_keywords_the_brand_lacks(db: Connection) -> None:
    user, _ = agency(db, "pro")
    own = brand(db, user)
    one, two = rival(db, own, "Alpha"), rival(db, own, "Beta")
    rank(db, own, "tax consultant lahore", 3, 1900, one)
    rank(db, own, "Tax Consultant Lahore", 9, 1900, two)  # Same keyword: the better position.
    rank(db, own, "ntn registration", 7, 5400, two)
    rank(db, own, "ntn registration", 15)  # The brand ranks: not an opportunity.
    rank(db, own, "audit firm", 35, 900, one)  # Beyond the first two pages.
    rank(db, own, "payroll help", 18, None, one)
    paused = rival(db, own, "Gone")
    db.execute("update competitors set status = 'paused' where id = %s", (paused,))
    rank(db, own, "bookkeeping", 2, 800, paused)  # A competitor no longer tracked.

    rows = store.opportunities(db, own)
    assert [(r.keyword, r.competitor, r.their_position) for r in rows] == [
        ("tax consultant lahore", "Alpha", 3),
        ("payroll help", "Alpha", 18),
    ]


def test_starter_sees_ten_rows_and_the_rest_locked(
    api: TestClient, db: Connection, keyed: Settings
) -> None:
    user, headers = agency(db, "starter")
    own = brand(db, user)
    competitor = rival(db, own)
    for n in range(14):
        rank(db, own, f"keyword {n:02d}", 5, 1000 - n, competitor)
    insert(db, "keyword_fetches", brand_id=own, provider="dataforseo", domain="x.example",
           status="succeeded", rows=14)  # fmt: skip

    body = api.get(f"/api/brands/{own}/keywords", headers=headers).json()
    assert body["state"] == "ready"
    assert (len(body["rows"]), body["total"], body["locked"], body["plan_limit"]) == (10, 14, 4, 10)
    assert body["estimate"] is True
    assert "Estimate from DataForSEO" in body["source"]
    assert body["data_as_of"] is not None
    top = api.get(f"/api/brands/{own}/keywords?top=3&q=keyword 1", headers=headers).json()
    assert [r["keyword"] for r in top["rows"]] == ["keyword 10", "keyword 11", "keyword 12"]
    assert top["total"] == 4


def test_free_is_refused_and_a_provider_that_is_off_shows_nothing(
    api: TestClient, db: Connection, settings: Settings
) -> None:
    free, free_headers = agency(db, "free")
    refused = api.get(f"/api/brands/{brand(db, free)}/keywords", headers=free_headers)
    assert refused.status_code == 402
    assert refused.json()["detail"]["required_plan"] == "starter"

    user, headers = agency(db, "pro")
    own = brand(db, user)
    rank(db, own, "tax consultant lahore", 3, 1900, rival(db, own))
    body = api.get(f"/api/brands/{own}/keywords", headers=headers).json()
    assert (body["state"], body["rows"], body["data_as_of"]) == ("provider_off", [], None)


def test_another_account_cannot_read_keywords(
    api: TestClient, db: Connection, keyed: Settings
) -> None:
    owner, _ = agency(db, "pro")
    _, other = agency(db, "pro")
    assert api.get(f"/api/brands/{brand(db, owner)}/keywords", headers=other).status_code == 404


def gsc(db: Connection, brand_id: UUID, rows: list[tuple[str, str, int, float]]) -> None:
    insert(db, "google_connections", brand_id=brand_id, provider="gsc", property="sc-domain:x",
           status="active", imported_through=date(2026, 12, 19))  # fmt: skip
    for n, (query, page, impressions, position) in enumerate(rows):
        insert(
            db, "gsc_metrics", brand_id=brand_id, date=date(2026, 12, 19) - timedelta(days=n % 3),
            page=page, query=query, clicks=0, impressions=impressions, position=position,
        )  # fmt: skip


def test_improvement_lists_weak_search_console_queries(
    api: TestClient, db: Connection, settings: Settings
) -> None:
    user, headers = agency(db, "pro")
    own = brand(db, user)
    path = f"/api/brands/{own}/keywords?kind=improvement"
    assert api.get(path, headers=headers).json()["state"] == "connect_search_console"

    today = datetime.now(UTC).date()
    gsc(db, own, [])
    for n, (query, impressions, position) in enumerate(
        [("tax filing", 300, 14.0), ("tax filing", 100, 22.0), ("ntn help", 50, 4.0),
         ("salary tax", 80, 11.5)]
    ):  # fmt: skip
        insert(
            db, "gsc_metrics", brand_id=own, date=today - timedelta(days=n + 1),
            page="https://own.example/tax", query=query, clicks=1, impressions=impressions,
            position=position,
        )  # fmt: skip
    rank(db, own, "tax filing", 16, 720)  # A volume estimate exists, but the provider is off.
    body = api.get(path, headers=headers).json()
    assert body["state"] == "ready"
    assert [(r["keyword"], r["our_position"], r["volume"]) for r in body["rows"]] == [
        ("tax filing", 16.0, None),  # (300 * 14 + 100 * 22) / 400
        ("salary tax", 11.5, None),
    ]
    assert body["estimate"] is False
    assert body["rows"][0]["url"] == "https://own.example/tax"


# Optimize ------------------------------------------------------------------------------------


def optimize(api: TestClient, own: UUID, headers: dict[str, str], **body: str) -> Any:
    return api.post(f"/api/brands/{own}/keywords/optimize", json=body, headers=headers)


def test_optimize_sends_a_missing_keyword_to_blog_writer_once(
    api: TestClient, db: Connection, keyed: Settings
) -> None:
    user, headers = agency(db, "pro")
    own = brand(db, user)
    rank(db, own, "tax consultant lahore", 3, 1900, rival(db, own, "Alpha"))
    insert(db, "keyword_fetches", brand_id=own, provider="dataforseo", domain="x.example",
           status="succeeded", rows=1)  # fmt: skip

    first = optimize(api, own, headers, kind="opportunity", keyword="Tax Consultant Lahore")
    assert first.status_code == 200
    assert first.json()["module"] == "blog_writer"
    assert first.json()["target"].startswith("/blog-writer?topic=tax%20consultant%20lahore")
    again = optimize(api, own, headers, kind="opportunity", keyword="tax consultant lahore")
    assert again.json()["task_id"] == first.json()["task_id"]
    task = db.execute(
        "select source, status, why from tasks where id = %s", (first.json()["task_id"],)
    ).fetchone()
    assert task is not None and task[:2] == ("keyword", "in_progress")
    assert "estimate from DataForSEO" in task[2][0]
    shown = api.get(f"/api/brands/{own}/keywords", headers=headers).json()["rows"][0]
    assert (shown["task_id"], shown["status"]) == (first.json()["task_id"], "in_progress")

    missing = optimize(api, own, headers, kind="opportunity", keyword="made up keyword")
    assert missing.status_code == 404


def test_optimize_sends_a_weak_query_to_improve_pages(
    api: TestClient, db: Connection, settings: Settings
) -> None:
    user, headers = agency(db, "pro")
    own = brand(db, user)
    page = insert(db, "pages", brand_id=own, url="https://own.example/tax")
    gsc(db, own, [])
    insert(
        db, "gsc_metrics", brand_id=own, date=datetime.now(UTC).date() - timedelta(days=2),
        page="https://own.example/tax", query="tax filing", clicks=0, impressions=40,
        position=18,
    )  # fmt: skip

    routed = optimize(api, own, headers, kind="improvement", keyword="tax filing").json()
    assert routed["module"] == "improve_pages"
    assert routed["target"] == f"/improve?task={routed['task_id']}"
    row = db.execute("select page_id, target_url from tasks where id = %s", (routed["task_id"],))
    assert row.fetchone() == (page, "https://own.example/tax")


def test_customers_cannot_write_keyword_rows(db: Connection) -> None:
    columns = db.execute(
        "select privilege_type from information_schema.role_table_grants "
        "where grantee = 'kyro_user' and table_name in ('keyword_ranks', 'keyword_fetches')"
    ).fetchall()
    assert {c for (c,) in columns} == {"SELECT"}
