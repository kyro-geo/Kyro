"""The dashboard's Google cards (FR-8.1, FT-73, BR-42): only imported rows, the period ends on
"data as of", missing days are 0 rather than left out, and no data means no number."""

from datetime import date, timedelta
from typing import Any

import psycopg
from fastapi.testclient import TestClient
from seed import insert
from test_brands_api import code, create, login
from test_spot_checks import on_starter

Connection = psycopg.Connection[Any]
AS_OF = date(2026, 12, 15)


def brand(api: TestClient, db: Connection) -> tuple[str, str, dict[str, str]]:
    headers = login(db)
    on_starter(db, headers)
    brand_id = create(api, headers)["id"]
    return f"/api/brands/{brand_id}/google/summary", brand_id, headers


def test_free_sees_the_lock(api: TestClient, db: Connection) -> None:
    headers = login(db)
    path = f"/api/brands/{create(api, headers)['id']}/google/summary"
    assert code(api.get(path, headers=headers)) == (402, "plan_required")


def test_no_data_means_no_number(api: TestClient, db: Connection) -> None:
    path, _, headers = brand(api, db)
    assert api.get(path, headers=headers).json() == {"ga4": None, "gsc": None}


def test_the_cards_add_up_what_was_imported(api: TestClient, db: Connection) -> None:
    path, brand_id, headers = brand(api, db)
    insert(db, "google_connections", brand_id=brand_id, provider="ga4", property="properties/1",
           property_name="Website", status="active", imported_through=AS_OF)  # fmt: skip
    insert(db, "google_connections", brand_id=brand_id, provider="gsc", property="sc-domain:x",
           property_name="x", status="reconnect", imported_through=AS_OF)  # fmt: skip
    for day, sessions in ((AS_OF, 100), (AS_OF - timedelta(days=2), 50)):
        insert(db, "ga4_daily", brand_id=brand_id, date=day, sessions=sessions)
    old = AS_OF - timedelta(days=30)  # One day before the period: not counted.
    insert(db, "ga4_daily", brand_id=brand_id, date=old, sessions=999)
    for source, channel, sessions, ai in (
        ("chatgpt.com", "AI Assistant", 6, True),
        ("chat.openai.com", "Referral", 2, True),
        ("perplexity.ai", "Referral", 3, True),
        ("google", "Organic Search", 120, False),
    ):
        insert(db, "ga4_metrics", brand_id=brand_id, date=AS_OF, channel=channel, source=source,
               country="PK", sessions=sessions, ai_referral=ai)  # fmt: skip
    insert(db, "gsc_daily", brand_id=brand_id, date=AS_OF, clicks=14, impressions=410)
    insert(db, "gsc_daily", brand_id=brand_id, date=AS_OF - timedelta(days=1), clicks=6,
           impressions=90)  # fmt: skip
    for country, clicks in (("PAK", 12), ("ARE", 2), ("ZZZ", 1)):
        insert(db, "gsc_countries", brand_id=brand_id, date=AS_OF, country=country, clicks=clicks,
               impressions=clicks * 10)  # fmt: skip

    body = api.get(path, headers=headers).json()
    ga4, gsc = body["ga4"], body["gsc"]
    assert (ga4["start"], ga4["as_of"]) == ("2026-11-16", "2026-12-15")
    assert (ga4["sessions"], ga4["ai_sessions"]) == (150, 11)
    assert len(ga4["daily_sessions"]) == 30
    assert ga4["daily_sessions"][-3:] == [
        {"date": "2026-12-13", "value": 50}, {"date": "2026-12-14", "value": 0},
        {"date": "2026-12-15", "value": 100},
    ]  # fmt: skip
    assert ga4["ai_sources"] == [
        {"name": "ChatGPT", "value": 8},
        {"name": "Perplexity", "value": 3},
    ]
    assert ga4["channels"][0] == {"name": "Organic Search", "value": 120}
    # History stays visible while the consent needs reconnecting (FR-8.1).
    assert (gsc["clicks"], gsc["impressions"]) == (20, 500)
    assert gsc["countries"] == [
        {"code": "PK", "clicks": 12, "impressions": 120},
        {"code": "AE", "clicks": 2, "impressions": 20},
        {"code": "ZZZ", "clicks": 1, "impressions": 10},
    ]


def test_the_period_can_be_a_week_or_a_quarter(api: TestClient, db: Connection) -> None:
    path, brand_id, headers = brand(api, db)
    for ago in (0, 6, 7, 89, 90):
        insert(db, "gsc_daily", brand_id=brand_id, date=AS_OF - timedelta(days=ago), clicks=1,
               impressions=1)  # fmt: skip
    for days, clicks in ((7, 2), (30, 3), (90, 4)):
        gsc = api.get(f"{path}?days={days}", headers=headers).json()["gsc"]
        assert (gsc["clicks"], len(gsc["daily_clicks"])) == (clicks, days)
    assert api.get(f"{path}?days=365", headers=headers).status_code == 422


def test_another_accounts_data_is_not_found(api: TestClient, db: Connection) -> None:
    path, brand_id, _ = brand(api, db)
    insert(db, "gsc_daily", brand_id=brand_id, date=AS_OF, clicks=1, impressions=1)
    stranger = login(db)
    on_starter(db, stranger)
    assert code(api.get(path, headers=stranger)) == (404, "brand_not_found")
