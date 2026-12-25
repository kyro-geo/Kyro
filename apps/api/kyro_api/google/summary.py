"""The dashboard's Google cards and graphs (FR-8.1, FT-73, BR-37, BR-42, D-052).

Only imported rows from the owner's own accounts, for the 7, 30 or 90 days that end on "data as of"
(90 is what the first import reads, so no day of a period was left unread). A
product with no imported data is null, and the screen shows a connect prompt instead of a number.
"""

from datetime import date, timedelta
from enum import IntEnum
from typing import Any
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel

from kyro_api.auth import CurrentUser
from kyro_api.brands import OwnBrand, limits
from kyro_api.db import Database, user_transaction
from kyro_api.errors import responses
from kyro_api.google.iso3 import alpha2

router = APIRouter(tags=["google"])


class Period(IntEnum):
    WEEK = 7
    MONTH = 30
    QUARTER = 90


# How a source is named on "AI traffic by source". Others keep GA4's source.
ASSISTANTS = (
    ("chatgpt.com", "ChatGPT"), ("openai.com", "ChatGPT"), ("perplexity.ai", "Perplexity"),
    ("gemini.google.com", "Gemini"), ("bard.google.com", "Gemini"), ("claude.ai", "Claude"),
    ("copilot.microsoft.com", "Copilot"), ("deepseek.com", "DeepSeek"), ("grok.com", "Grok"),
    ("x.ai", "Grok"), ("meta.ai", "Meta AI"),
)  # fmt: skip


class Day(BaseModel):
    date: date
    value: int


class Named(BaseModel):
    name: str
    value: int


class Country(BaseModel):
    code: str  # ISO alpha-2 when known, otherwise Search Console's alpha-3.
    clicks: int
    impressions: int


class Ga4Summary(BaseModel):
    property_name: str | None
    start: date
    as_of: date
    sessions: int
    ai_sessions: int  # Undercounted: many assistants send no referrer (R-15).
    daily_sessions: list[Day]  # Every day of the period, 0 where GA4 had none.
    daily_ai_sessions: list[Day]
    channels: list[Named]
    ai_sources: list[Named]


class GscSummary(BaseModel):
    property_name: str | None
    start: date
    as_of: date
    clicks: int
    impressions: int
    daily_clicks: list[Day]
    daily_impressions: list[Day]
    countries: list[Country]


class GoogleSummary(BaseModel):
    ga4: Ga4Summary | None
    gsc: GscSummary | None


def assistant(source: str) -> str:
    host = source.lower().removeprefix("www.")
    for domain, name in ASSISTANTS:
        if host == domain or host.endswith("." + domain):
            return name
    return source


def _days(start: date, end: date, values: dict[date, int]) -> list[Day]:
    count = (end - start).days + 1
    return [
        Day(date=d, value=values.get(d, 0)) for d in (start + timedelta(n) for n in range(count))
    ]


def _period(
    connection: Any, brand_id: UUID, product: str, table: str, days: int
) -> tuple[Any, date, date] | None:
    row = connection.execute(
        f"select (select property_name from google_connections where brand_id = %(b)s "  # noqa: S608
        f"  and provider = %(p)s), coalesce((select imported_through from google_connections "
        f"  where brand_id = %(b)s and provider = %(p)s), (select max(date) from {table} "
        f"  where brand_id = %(b)s))",
        {"b": brand_id, "p": product},
    ).fetchone()
    if row is None or row[1] is None:
        return None
    end: date = row[1]
    return row[0], end - timedelta(days=days - 1), end


def _ga4(connection: Any, brand_id: UUID, days: int) -> Ga4Summary | None:
    period = _period(connection, brand_id, "ga4", "ga4_daily", days)
    if period is None:
        return None
    name, start, end = period
    window = {"b": brand_id, "s": start, "e": end}
    with connection.pipeline():  # One round trip.
        asked_daily = connection.execute(
            "select date, sessions from ga4_daily "
            "where brand_id = %(b)s and date between %(s)s and %(e)s",
            window,
        )
        asked_any = connection.execute(
            "select 1 from ga4_metrics where brand_id = %(b)s limit 1", window
        )
        asked_ai = connection.execute(
            "select date, sum(sessions)::int from ga4_metrics where brand_id = %(b)s "
            "and ai_referral and date between %(s)s and %(e)s group by date",
            window,
        )
        asked_channels = connection.execute(
            "select channel, sum(sessions)::int from ga4_metrics where brand_id = %(b)s "
            "and date between %(s)s and %(e)s group by channel order by 2 desc, 1 limit 8",
            window,
        )
        asked_sources = connection.execute(
            "select source, sum(sessions)::int from ga4_metrics where brand_id = %(b)s "
            "and ai_referral and date between %(s)s and %(e)s group by source",
            window,
        )
    daily = dict(asked_daily.fetchall())
    if not daily and not asked_any.fetchone():
        return None
    ai_daily = dict(asked_ai.fetchall())
    channels = asked_channels.fetchall()
    sources: dict[str, int] = {}
    for source, sessions in asked_sources.fetchall():
        sources[assistant(source)] = sources.get(assistant(source), 0) + sessions
    return Ga4Summary(
        property_name=name,
        start=start,
        as_of=end,
        sessions=sum(daily.values()),
        ai_sessions=sum(ai_daily.values()),
        daily_sessions=_days(start, end, daily),
        daily_ai_sessions=_days(start, end, ai_daily),
        channels=[Named(name=c, value=v) for c, v in channels],
        ai_sources=[
            Named(name=n, value=v)
            for n, v in sorted(sources.items(), key=lambda item: (-item[1], item[0]))
        ][:8],
    )


def _gsc(connection: Any, brand_id: UUID, days: int) -> GscSummary | None:
    period = _period(connection, brand_id, "gsc", "gsc_daily", days)
    if period is None:
        return None
    name, start, end = period
    window = {"b": brand_id, "s": start, "e": end}
    with connection.pipeline():  # One round trip.
        asked_rows = connection.execute(
            "select date, clicks, impressions from gsc_daily where brand_id = %(b)s "
            "and date between %(s)s and %(e)s",
            window,
        )
        asked_countries = connection.execute(
            "select country, sum(clicks)::int, sum(impressions)::int from gsc_countries "
            "where brand_id = %(b)s and date between %(s)s and %(e)s group by country "
            "order by 2 desc, 3 desc, 1 limit 10",
            window,
        )
    rows = asked_rows.fetchall()
    if not rows:
        return None
    countries = asked_countries.fetchall()
    return GscSummary(
        property_name=name,
        start=start,
        as_of=end,
        clicks=sum(r[1] for r in rows),
        impressions=sum(r[2] for r in rows),
        daily_clicks=_days(start, end, {r[0]: r[1] for r in rows}),
        daily_impressions=_days(start, end, {r[0]: r[2] for r in rows}),
        countries=[Country(code=alpha2(c) or c, clicks=k, impressions=i) for c, k, i in countries],
    )


@router.get(
    "/api/brands/{brand_id}/google/summary",
    operation_id="getGoogleSummary",
    responses=responses(401, 402, 403, 404),
)
def get_summary(
    brand: OwnBrand, user: CurrentUser, connection: Database, days: Period = Period.MONTH
) -> GoogleSummary:
    limits(connection, user).require("google_data")
    with user_transaction(connection, user):
        return GoogleSummary(
            ga4=_ga4(connection, brand.id, days), gsc=_gsc(connection, brand.id, days)
        )
