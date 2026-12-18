"""The daily import of GA4 and Search Console data for one brand (FR-8.9, D-052).

Idempotent: each product's days in the window are replaced in one transaction, so a retry or a
second worker leaves the same rows. The first import reads `google_backfill_days`; later ones
re-read the last `google_reread_days` days, which Google revises. Today is never read: it is
incomplete. Every import is logged in `llm_calls` with cost 0, so the team sees Google's health.
"""

import time
from collections.abc import Callable
from datetime import date, timedelta
from decimal import Decimal
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID

import psycopg
import structlog
from psycopg import sql

from kyro_api.db import only_one
from kyro_api.google import store
from kyro_api.google.data import ga4_report, gsc_query
from kyro_api.google.oauth import GoogleError
from kyro_api.google.store import Google, NotConnectedError, ReconnectError
from kyro_api.logs import current_correlation_id
from kyro_api.settings import Settings

log = structlog.stdlib.get_logger(__name__)
Connection = psycopg.Connection[Any]
AI_CHANNEL = "AI Assistant"  # GA4's default channel group for ChatGPT, Gemini, Copilot and others.
API_NAMES = {"ga4": "analyticsdata/v1beta", "gsc": "searchconsole/v3"}


def is_ai_referral(channel: str, source: str, domains: tuple[str, ...]) -> bool:
    if channel == AI_CHANNEL:
        return True
    host = source.strip().lower()
    host = urlsplit(host).hostname or host if "://" in host else host.split("/")[0]
    host = host.removeprefix("www.")
    return any(host == domain or host.endswith("." + domain) for domain in domains)


def window(imported_through: date | None, today: date, settings: Settings) -> tuple[date, date]:
    end = today - timedelta(days=1)
    if imported_through is None:
        return end - timedelta(days=settings.google_backfill_days - 1), end
    start = min(imported_through, end) - timedelta(days=settings.google_reread_days - 1)
    return max(start, end - timedelta(days=settings.google_backfill_days - 1)), end


def _replace(
    connection: Connection,
    table: str,
    brand_id: UUID,
    start: date,
    end: date,
    columns: list[str],
    rows: list[tuple[Any, ...]],
) -> None:
    connection.execute(
        sql.SQL("delete from {} where brand_id = %s and date between %s and %s").format(
            sql.Identifier(table)
        ),
        (brand_id, start, end),
    )
    if not rows:
        return
    statement = sql.SQL("copy {} ({}) from stdin").format(
        sql.Identifier(table), sql.SQL(", ").join(map(sql.Identifier, ["brand_id", *columns]))
    )
    with connection.cursor().copy(statement) as copy:
        for row in rows:
            copy.write_row((brand_id, *row))


def _day(value: str) -> date | None:
    try:
        return (
            date.fromisoformat(value)
            if "-" in value
            else date.fromisoformat(f"{value[:4]}-{value[4:6]}-{value[6:8]}")
        )
    except ValueError:
        return None


def _ga4(
    google: Google, token: str, prop: str, start: date, end: date, settings: Settings
) -> tuple[list[tuple[Any, ...]], list[tuple[Any, ...]], date | None]:
    first, last = start.isoformat(), end.isoformat()
    most = settings.google_most_rows
    daily = []
    for (day_text,), sessions in ga4_report(
        google.data, token, prop, first, last, ["date"], most_rows=most
    ):
        day = _day(day_text)
        if day is not None and start <= day <= end:
            daily.append((day, sessions))
    detail: dict[tuple[date, str, str, str], int] = {}
    dimensions = ["date", "sessionDefaultChannelGroup", "sessionSource", "countryId"]
    for (day_text, channel, source, country), sessions in ga4_report(
        google.data, token, prop, first, last, dimensions, most_rows=most
    ):
        day = _day(day_text)
        if day is not None and start <= day <= end:
            key = (day, channel or "(not set)", source or "(not set)", country or "(not set)")
            detail[key] = detail.get(key, 0) + sessions
    rows = [
        (*key, sessions, is_ai_referral(key[1], key[2], settings.ai_referrer_domains))
        for key, sessions in detail.items()
    ]
    # A GA4 report is complete for past days, including days without a session.
    return daily, rows, end


def _gsc(
    google: Google, token: str, site: str, start: date, end: date, settings: Settings
) -> tuple[list[tuple[Any, ...]], list[tuple[Any, ...]], list[tuple[Any, ...]], date | None]:
    first, last = start.isoformat(), end.isoformat()
    most = settings.google_most_rows

    def query(dimensions: list[str]) -> list[tuple[list[str], int, int, float | None]]:
        return gsc_query(google.data, token, site, first, last, dimensions, most_rows=most)

    daily = [
        (day, clicks, impressions, position)
        for (day_text,), clicks, impressions, position in query(["date"])
        if (day := _day(day_text)) is not None and start <= day <= end
    ]
    countries: dict[tuple[date, str], tuple[int, int]] = {}
    for (day_text, country), clicks, impressions, _ in query(["date", "country"]):
        day, code = _day(day_text), country.upper()
        if day is not None and start <= day <= end and len(code) == 3 and code.isalpha():
            old = countries.get((day, code), (0, 0))
            countries[(day, code)] = (old[0] + clicks, old[1] + impressions)
    detail = {
        (day, page[:2000], text[:1000]): (clicks, impressions, position)
        for (day_text, page, text), clicks, impressions, position in query(
            ["date", "page", "query"]
        )
        if (day := _day(day_text)) is not None and start <= day <= end
    }
    # Search Console leaves out days it has not finished: the last day with data is "as of".
    newest = max((row[0] for row in daily), default=None)
    return (
        daily,
        [(*key, *value) for key, value in countries.items()],
        [(*key, *value) for key, value in detail.items()],
        newest,
    )


def _log_call(
    connection: Connection, brand_id: UUID, product: str, started: float, error: str | None
) -> None:
    connection.execute(
        "insert into llm_calls (user_id, brand_id, provider, model_id, purpose, cost_usd, status, "
        "error_code, latency_ms, correlation_id) select user_id, id, 'google', %s, "
        "'google_import', %s, %s, %s, %s, %s from brands where id = %s",
        (
            API_NAMES[product], Decimal(0), "failed" if error else "succeeded", error,
            int((time.monotonic() - started) * 1000), current_correlation_id(), brand_id,
        ),
    )  # fmt: skip


def _import_product(
    connection: Connection,
    google: Google,
    brand_id: UUID,
    token: str,
    row: dict[str, Any],
    today: date,
    settings: Settings,
) -> None:
    product, prop = row["provider"], row["property"]
    start, end = window(row["imported_through"], today, settings)
    started = time.monotonic()
    try:
        if product == "ga4":
            daily, detail, through = _ga4(google, token, prop, start, end, settings)
        else:
            daily, countries, detail, through = _gsc(google, token, prop, start, end, settings)
    except GoogleError as error:
        _log_call(connection, brand_id, product, started, error.code)
        # 401 or 403: the Google account lost access to this property.
        status = "reconnect" if error.code == "google_access_denied" else "active"
        connection.execute(
            "update google_connections set error_code = %s, status = %s "
            "where brand_id = %s and provider = %s",
            (error.code, status, brand_id, product),
        )
        log.warning(
            "google_import_failed", brand_id=str(brand_id), product=product, code=error.code
        )
        return
    with connection.transaction():
        # The property may have changed while Google was answering: then store nothing.
        current = connection.execute(
            "select property from google_connections where brand_id = %s and provider = %s "
            "for update",
            (brand_id, product),
        ).fetchone()
        if current is None or current[0] != prop:
            return
        if product == "ga4":
            _replace(connection, "ga4_daily", brand_id, start, end, ["date", "sessions"], daily)
            columns = ["date", "channel", "source", "country", "sessions", "ai_referral"]
            _replace(connection, "ga4_metrics", brand_id, start, end, columns, detail)
        else:
            columns = ["date", "clicks", "impressions", "position"]
            _replace(connection, "gsc_daily", brand_id, start, end, columns, daily)
            columns = ["date", "country", "clicks", "impressions"]
            _replace(connection, "gsc_countries", brand_id, start, end, columns, countries)
            columns = ["date", "page", "query", "clicks", "impressions", "position"]
            _replace(connection, "gsc_metrics", brand_id, start, end, columns, detail)
        connection.execute(
            "update google_connections set error_code = null, last_import_at = now(), "
            "imported_through = greatest(coalesce(imported_through, %s), %s) "
            "where brand_id = %s and provider = %s",
            (through, through, brand_id, product),
        )
        _log_call(connection, brand_id, product, started, None)


def import_brand(
    connection: Connection,
    google: Google,
    brand_id: UUID,
    settings: Settings,
    today: Callable[[], date] = date.today,
) -> int:
    """Imports every active product of the brand. Returns how many were imported. One worker per
    brand at a time; a second returns at once."""
    with only_one(connection, brand_id) as mine:
        if not mine:
            return 0
        rows = connection.execute(
            "update google_connections set last_attempt_at = now() "
            "where brand_id = %s and status = 'active' "
            "returning provider, property, imported_through",
            (brand_id,),
        ).fetchall()
        if not rows:
            return 0
        try:
            token, scopes = store.access(connection, google, brand_id)
        except (NotConnectedError, ReconnectError):
            return 0
        except GoogleError as error:
            connection.execute(
                "update google_connections set error_code = %s where brand_id = %s",
                (error.code, brand_id),
            )
            return 0
        done = 0
        for provider, prop, through in rows:
            if provider not in store.products_of(scopes):
                continue
            item = {"provider": provider, "property": prop, "imported_through": through}
            _import_product(connection, google, brand_id, token, item, today(), settings)
            done += 1
        return done


def due_brands(connection: Connection) -> list[UUID]:
    """Brands with an active connection not imported in the last 20 hours, and not tried in the
    last hour. Safe to run often."""
    rows = connection.execute(
        "select distinct c.brand_id from google_connections c join brands b on b.id = c.brand_id "
        "where c.status = 'active' and b.archived_at is null "
        "and (c.last_import_at is null or c.last_import_at < now() - interval '20 hours') "
        "and (c.last_attempt_at is null or c.last_attempt_at < now() - interval '1 hour') "
        "limit 500"
    ).fetchall()
    return [brand_id for (brand_id,) in rows]
