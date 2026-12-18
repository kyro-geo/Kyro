"""The daily Google import (FR-8.9, FT-73, FT-93, D-052) against a fake Google in the documented
formats: idempotent, revised days replaced, failures kept visible, history kept."""

from datetime import date, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

import psycopg
import pytest
from google_fake import FakeGoogle
from kyro_api.google.importer import due_brands, import_brand
from kyro_api.settings import Settings
from seed import create_user, insert

Connection = psycopg.Connection[Any]
TODAY = date(2026, 12, 18)
DAY = TODAY - timedelta(days=3)  # 2026-12-15


@pytest.fixture
def fake() -> FakeGoogle:
    google = FakeGoogle()
    ymd = DAY.strftime("%Y%m%d")
    google.ga4_daily = [([ymd], 120)]
    google.ga4_detail = [
        ([ymd, "AI Assistant", "chatgpt.com", "PK"], 5),
        ([ymd, "Referral", "perplexity.ai", "PK"], 2),
        ([ymd, "Organic Search", "google", "PK"], 90),
        ([ymd, "Direct", "(direct)", "AE"], 23),
    ]
    day = DAY.isoformat()
    google.gsc = {
        ("date",): [([day], 14, 410, 8.4)],
        ("date", "country"): [([day, "pak"], 12, 380, 8.0), ([day, "are"], 2, 30, 11.0)],
        ("date", "page", "query"): [
            ([day, "https://shop.example/", "dentist lahore"], 9, 200, 6.1)
        ],
    }
    return google


def brand_with(connection: Connection, fake: FakeGoogle, **state: Any) -> UUID:
    user = create_user(connection)
    brand = insert(connection, "brands", user_id=user, domain=f"x{user.hex[:8]}.example")
    key_id, sealed = fake.google.box.seal(brand, "1//refresh-made-up")
    scopes = fake.scopes.split()
    insert(connection, "google_tokens", brand_id=brand, ciphertext=sealed, key_id=key_id,
           scopes=scopes)  # fmt: skip
    for provider, prop in (("ga4", "properties/111"), ("gsc", "sc-domain:shop.example")):
        insert(connection, "google_connections", brand_id=brand, provider=provider, property=prop,
               status="active", google_email="owner@example.test", **state)  # fmt: skip
    return brand


def run(connection: Connection, fake: FakeGoogle, brand: UUID, **settings: Any) -> int:
    return import_brand(
        connection, fake.google, brand, Settings(_env_file=None, **settings), lambda: TODAY
    )


def table(connection: Connection, name: str, brand: UUID) -> list[tuple[Any, ...]]:
    query = f"select * from public.{name} where brand_id = %s order by 2, 3"  # noqa: S608
    return [row[1:-1] for row in connection.execute(query, (brand,)).fetchall()]


def test_the_first_import_reads_90_days_and_stores_what_google_shows(
    connection: Connection, fake: FakeGoogle
) -> None:
    brand = brand_with(connection, fake)
    assert run(connection, fake, brand) == 2
    ga4_range = fake.bodies[0]["dateRanges"][0]
    assert ga4_range == {"startDate": "2026-09-19", "endDate": "2026-12-17"}
    assert {b["startDate"] for b in fake.bodies[2:]} == {"2026-09-19"}
    assert all(b["type"] == "web" and b["dataState"] == "final" for b in fake.bodies[2:])

    assert table(connection, "ga4_daily", brand) == [(DAY, 120)]
    assert sorted(table(connection, "ga4_metrics", brand)) == sorted([
        (DAY, "AI Assistant", "chatgpt.com", "PK", 5, True),
        (DAY, "Referral", "perplexity.ai", "PK", 2, True),
        (DAY, "Organic Search", "google", "PK", 90, False),
        (DAY, "Direct", "(direct)", "AE", 23, False),
    ])  # fmt: skip
    assert table(connection, "gsc_daily", brand) == [(DAY, 14, 410, Decimal("8.40"))]
    assert table(connection, "gsc_countries", brand) == [(DAY, "ARE", 2, 30), (DAY, "PAK", 12, 380)]
    assert table(connection, "gsc_metrics", brand) == [
        (DAY, "https://shop.example/", "dentist lahore", 9, 200, Decimal("6.10"))
    ]
    rows = connection.execute(
        "select provider, imported_through, error_code, last_import_at is not null "
        "from google_connections where brand_id = %s order by provider",
        (brand,),
    ).fetchall()
    # GA4 is complete up to yesterday; Search Console only up to its last day with data.
    assert rows == [("ga4", TODAY - timedelta(days=1), None, True), ("gsc", DAY, None, True)]
    calls = connection.execute(
        "select provider, model_id, purpose, cost_usd, status from llm_calls where brand_id = %s "
        "order by model_id",
        (brand,),
    ).fetchall()
    assert [tuple(map(str, c)) for c in calls] == [
        ("google", "analyticsdata/v1beta", "google_import", "0.000000", "succeeded"),
        ("google", "searchconsole/v3", "google_import", "0.000000", "succeeded"),
    ]


def test_running_twice_leaves_the_same_rows(connection: Connection, fake: FakeGoogle) -> None:
    brand = brand_with(connection, fake)
    run(connection, fake, brand)
    first = {name: table(connection, name, brand) for name in ("ga4_metrics", "gsc_metrics")}
    connection.execute("update google_connections set imported_through = null")
    run(connection, fake, brand)
    assert {name: table(connection, name, brand) for name in first} == first


def test_later_imports_reread_the_last_days_and_take_revisions(
    connection: Connection, fake: FakeGoogle
) -> None:
    brand = brand_with(connection, fake, imported_through=DAY)
    insert(connection, "gsc_daily", brand_id=brand, date=DAY, clicks=3, impressions=50)
    old = DAY - timedelta(days=30)
    insert(connection, "gsc_daily", brand_id=brand, date=old, clicks=7, impressions=70)
    run(connection, fake, brand)
    assert fake.bodies[0]["dateRanges"][0] == {"startDate": "2026-12-11", "endDate": "2026-12-17"}
    assert table(connection, "gsc_daily", brand) == [
        (old, 7, 70, None), (DAY, 14, 410, Decimal("8.40")),
    ]  # fmt: skip


def test_a_revoked_consent_asks_to_reconnect_and_keeps_history(
    connection: Connection, fake: FakeGoogle
) -> None:
    brand = brand_with(connection, fake)
    insert(connection, "ga4_daily", brand_id=brand, date=DAY, sessions=4)
    fake.revoked = True
    assert run(connection, fake, brand) == 0
    statuses = connection.execute(
        "select distinct status, error_code from google_connections where brand_id = %s", (brand,)
    ).fetchall()
    assert statuses == [("reconnect", "google_consent_revoked")]
    assert table(connection, "ga4_daily", brand) == [(DAY, 4)]


@pytest.mark.parametrize(
    ("status", "code", "connection_status"),
    [(403, "google_access_denied", "reconnect"), (503, "google_error", "active")],
)
def test_a_failed_report_is_shown_and_stores_nothing(
    connection: Connection, fake: FakeGoogle, status: int, code: str, connection_status: str
) -> None:
    brand = brand_with(connection, fake)
    fake.report_status = status
    run(connection, fake, brand)
    rows = connection.execute(
        "select distinct status, error_code, imported_through from google_connections "
        "where brand_id = %s",
        (brand,),
    ).fetchall()
    assert rows == [(connection_status, code, None)]
    assert table(connection, "gsc_daily", brand) == []
    failed = connection.execute(
        "select count(*) from llm_calls where brand_id = %s and status = 'failed' "
        "and error_code = %s",
        (brand, code),
    ).fetchone()
    assert failed == (2,)


def test_an_unticked_product_is_not_imported(connection: Connection, fake: FakeGoogle) -> None:
    fake.scopes = "openid https://www.googleapis.com/auth/webmasters.readonly"
    brand = brand_with(connection, fake)
    assert run(connection, fake, brand) == 1
    assert table(connection, "ga4_daily", brand) == []


def test_too_many_rows_stops_the_import(connection: Connection, fake: FakeGoogle) -> None:
    brand = brand_with(connection, fake)
    page = [([DAY.isoformat(), f"https://shop.example/{n}", f"q{n}"], 1, 1, 1.0)
            for n in range(25_000)]  # fmt: skip
    fake.gsc[("date", "page", "query")] = page * 2
    run(connection, fake, brand, google_most_rows=25_000)
    (code,) = connection.execute(
        "select error_code from google_connections where brand_id = %s and provider = 'gsc'",
        (brand,),
    ).fetchone()  # type: ignore[misc]
    assert code == "google_too_many_rows"


def test_due_brands(connection: Connection, fake: FakeGoogle) -> None:
    fresh = brand_with(connection, fake)
    imported = brand_with(connection, fake)
    connection.execute(
        "update google_connections set last_import_at = now() where brand_id = %s", (imported,)
    )
    tried = brand_with(connection, fake)
    connection.execute(
        "update google_connections set last_attempt_at = now() where brand_id = %s", (tried,)
    )
    archived = brand_with(connection, fake)
    connection.execute(
        "update brands set status = 'archived', archived_at = now() where id = %s", (archived,)
    )
    due = set(due_brands(connection))
    assert fresh in due
    assert not due & {imported, tried, archived}


def test_one_worker_per_brand(connection: Connection, fake: FakeGoogle, database_url: str) -> None:
    brand = brand_with(connection, fake)
    connection.commit()
    try:
        with psycopg.connect(database_url, autocommit=True) as other:
            other.execute("select pg_advisory_lock(hashtextextended(%s, 0))", (str(brand),))
            with psycopg.connect(database_url, autocommit=True) as worker:
                assert run(worker, fake, brand) == 0
            other.execute("select pg_advisory_unlock_all()")
    finally:
        connection.execute("delete from auth.users where id = (select user_id from brands "
                           "where id = %s)", (brand,))  # fmt: skip
        connection.commit()
