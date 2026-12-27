"""Each plan shows only its own history, and hides the rest without deleting it (FR-10.20, BR-49,
D-139). The rows are made up."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from kyro_api import entitlements, retention
from psycopg.types.json import Jsonb
from seed import create_user, insert, seed_account
from test_brands_api import token
from test_plan_limits import subscribe

Connection = psycopg.Connection[Any]
NOW = datetime.now(UTC)
WEEKLY = ("probe_runs", "scores", "sov_snapshots")
DAILY = ("ga4_daily", "ga4_metrics", "gsc_daily", "gsc_countries", "gsc_metrics")


@pytest.mark.parametrize(
    "change",
    [
        "",
        "status = 'trialing', trial_end = now() + interval '1 hour'",
        "status = 'trialing', trial_end = now() - interval '1 hour'",
        "current_period_end = now() - interval '6 days'",
        "current_period_end = now() - interval '8 days'",
        "current_period_end = now() - interval '1 hour', cancel_at_period_end = true",
        "cancel_at_period_end = true",
        "status = 'past_due', past_due_since = now() - interval '6 days'",
        "status = 'past_due', past_due_since = now() - interval '8 days'",
        "status = 'ended'",
    ],
)
@pytest.mark.parametrize("plan", ["free", "starter", "pro", "agency"])
def test_the_database_counts_the_same_history_as_the_server(
    db: Connection, plan: str, change: str
) -> None:
    user = create_user(db)
    if plan != "free":
        subscribe(db, user, plan, current_period_start=NOW - timedelta(days=60))
        if change:
            db.execute(f"update subscriptions set {change} where user_id = %s", (user,))  # type: ignore[arg-type]  # noqa: S608
    _same_start(db, user)


@pytest.mark.parametrize("value", [90, 0, None, -1, "all", True, 1.5])
def test_an_adjustment_by_the_team_counts_on_both_sides(db: Connection, value: Any) -> None:
    user = create_user(db)
    insert(db, "entitlement_overrides", user_id=user, key="history_days", value=Jsonb(value),
           reason="test", expires_at=NOW + timedelta(days=1))  # fmt: skip
    _same_start(db, user)


def _same_start(db: Connection, user: UUID) -> None:
    row = db.execute("select now(), private.history_start(%s) = '-infinity', case when "
                     "private.history_start(%s) > '-infinity' then private.history_start(%s) end",
                     (user, user, user)).fetchone()  # fmt: skip
    assert row is not None
    now, everything, start = row
    rights = entitlements.load(db, user, now=now)
    cutoff = retention._cutoff(now, rights.limit("history_days"), rights.limit("history_months"))
    assert everything == (cutoff is None)
    assert cutoff is None or abs(cutoff - start) < timedelta(seconds=5)


def _aged(db: Connection, plan: str, days: int) -> tuple[UUID, str]:
    """An account with a row in every table, whose measurements are `days` old."""
    account = seed_account(db, f"aged {uuid4().hex[:8]}")
    user, brand = account.user_id, account.brand_id
    db.execute("update auth.users set confirmed_at = now() where id = %s", (user,))
    db.execute("update brands set status = 'active', name = 'Shop', category = 'shops' "
               "where id = %s", (brand,))  # fmt: skip
    db.execute("delete from subscriptions where user_id = %s", (user,))
    if plan != "free":
        subscribe(db, user, plan)
    day = NOW.date() - timedelta(days=days)
    insert(db, "ga4_daily", brand_id=brand, date=day, sessions=7)
    insert(db, "ga4_metrics", brand_id=brand, date=day, channel="AI Assistant",
           source="chatgpt.com", country="PK", sessions=7, ai_referral=True)  # fmt: skip
    insert(db, "gsc_countries", brand_id=brand, date=day, country="PAK", clicks=1, impressions=9)
    insert(db, "gsc_metrics", brand_id=brand, date=day, page="https://shop.example/", query="shop",
           clicks=1, impressions=9)  # fmt: skip
    week = day - timedelta(days=day.weekday())
    for table in WEEKLY:
        db.execute(f"update {table} set week = %s where brand_id = %s", (week, brand))  # type: ignore[arg-type]  # noqa: S608
    db.execute("update gsc_daily set date = %s where brand_id = %s", (day, brand))
    db.execute("update spot_checks set created_at = %s where brand_id = %s", (day, brand))
    return user, str(brand)


def _screens(api: TestClient, user: UUID, brand: str) -> dict[str, Any]:
    """What every screen of the brand reads: each GET that needs only the brand."""
    headers = {"Authorization": f"Bearer {token(user)}"}
    paths = [path for path, methods in api.get("/openapi.json").json()["paths"].items()
             if "get" in methods and path.startswith("/api/brands")
             and path.count("{") <= 1]  # fmt: skip
    assert len(paths) > 20
    found = {}
    for path in [*paths, "/api/account/brands"]:
        reply = api.get(path.replace("{brand_id}", brand), headers=headers)
        assert reply.status_code < 500 or "_unavailable" in reply.text, (path, reply.text)
        body = reply.json()
        if isinstance(body, dict):
            body.pop("generated_at", None)  # The report's own clock.
        found[path] = (reply.status_code, body)
    return found


@pytest.mark.parametrize(("plan", "days"), [("free", 45), ("starter", 220)])
def test_every_screen_shows_what_it_would_show_after_a_deletion(
    api: TestClient, db: Connection, database_url: str, plan: str, days: int
) -> None:
    user, brand = _aged(db, plan, days)
    hidden = _screens(api, user, brand)
    kept = db.execute("select count(*) from probe_runs where brand_id = %s", (brand,)).fetchone()
    assert kept == (2,)  # Hidden, not deleted.
    assert hidden["/api/brands/{brand_id}/results"] == (200, [])
    assert hidden["/api/brands/{brand_id}"][1]["results_hidden"] is True
    assert hidden["/api/account/brands"][1]["brands"][0]["measured"] is True

    with psycopg.connect(database_url, autocommit=True) as connection:
        retention.run(connection, delete=True)
    for table in ("ga4_metrics", "gsc_metrics"):  # The job does not delete these details yet.
        db.execute(
            f"delete from {table} where brand_id = %s and date < %s",  # type: ignore[arg-type]  # noqa: S608
            (brand, NOW.date() - timedelta(days=40)),
        )
    deleted = _screens(api, user, brand)
    differs = [path for path in hidden if hidden[path] != deleted[path]]
    assert not differs


@pytest.mark.parametrize(
    ("plan", "days", "shown"),
    [("free", 20, 1), ("free", 45, 0), ("starter", 45, 1), ("starter", 150, 1),
     ("starter", 220, 0), ("pro", 900, 1), ("agency", 900, 1)],
)  # fmt: skip
def test_each_plan_sees_its_own_history(
    api: TestClient, db: Connection, plan: str, days: int, shown: int
) -> None:
    user, brand = _aged(db, plan, days)
    headers = {"Authorization": f"Bearer {token(user)}"}
    results = api.get(f"/api/brands/{brand}/results", headers=headers).json()
    assert len(results) == shown
    assert api.get(f"/api/brands/{brand}", headers=headers).json()["results_hidden"] is not bool(
        shown
    )


def test_an_upgrade_shows_the_history_again_and_the_export_always_has_it(
    api: TestClient, db: Connection
) -> None:
    user, brand = _aged(db, "free", 45)
    headers = {"Authorization": f"Bearer {token(user)}"}
    assert api.get(f"/api/brands/{brand}/results", headers=headers).json() == []
    assert "Private answer of account aged" in api.get("/api/account/export", headers=headers).text
    subscribe(db, user, "pro")
    assert len(api.get(f"/api/brands/{brand}/results", headers=headers).json()) == 1


@pytest.mark.parametrize(
    ("plan", "days", "weeks"), [("free", 45, 0), ("free", 20, 1), ("pro", 45, 1)]
)
def test_the_measure_tabs_follow_the_plan(
    api: TestClient, db: Connection, plan: str, days: int, weeks: int
) -> None:
    """They compare with the server's rights, so they need their own limit (found in review)."""
    user, brand = _aged(db, plan, days)
    headers = {"Authorization": f"Bearer {token(user)}"}
    db.execute(
        "update probe_runs set parsed_at = now(), parser_version = 't' where brand_id = %s",
        (brand,),
    )
    db.execute("update change_sets set prompt_panel = (select jsonb_agg(text) from prompts "
               "where brand_id = %s) where brand_id = %s", (brand, brand))  # fmt: skip
    db.execute("update article_drafts set prompt_ids = array(select id from prompts "
               "where brand_id = %s) where brand_id = %s", (brand, brand))  # fmt: skip
    for table, path in (("change_sets", "change-sets"), ("article_drafts", "blog/drafts")):
        [(found,)] = db.execute(f"select id from {table} where brand_id = %s", (brand,)).fetchall()  # type: ignore[arg-type]  # noqa: S608
        tab = api.get(f"/api/brands/{brand}/{path}/{found}/measure", headers=headers).json()
        assert len(tab["weekly"]) == weeks
        assert tab["before"]["answers"] == weeks
        assert ("older than the history" in tab["note"]) is (weeks == 0)


def test_the_assistant_knows_that_the_answers_are_hidden(db: Connection) -> None:
    from kyro_api.assistant import context
    from kyro_api.brands import own_brand

    user, brand = _aged(db, "free", 45)
    rights = entitlements.load(db, user)
    built = context.build(db, rights, own_brand(UUID(brand), user, db), "dashboard")
    assert built["score"] == built["engines"] == built["off_site_work"] == context.HIDDEN
