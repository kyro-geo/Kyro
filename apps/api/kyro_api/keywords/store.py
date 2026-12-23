"""Fetching and reading keyword data (FR-3.6, FR-3.7, R-12, D-094, D-095).

Provider rows are fetched for the brand's domain and each tracked competitor at most once in 7
days, through the spend guard, and stored in `keyword_ranks`. Opportunities are computed from those
rows when read. Keyword improvement reads the customer's own Search Console queries, which need no
paid provider.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import partial
from typing import Any, Literal
from uuid import UUID

import psycopg
import structlog
from psycopg.rows import dict_row

from kyro_api import entitlements
from kyro_api.keywords.providers import DataForSEO, Ranked
from kyro_api.measure.provider import ProviderError, Usage
from kyro_api.measure.spend import Payer, ProviderPausedError, SpendCapReachedError, SpendGuard

log = structlog.stdlib.get_logger(__name__)
Connection = psycopg.Connection[Any]

CACHE = timedelta(days=7)  # FR-3.6: "Data cached for 7 days".
RETRY_FAILED = timedelta(days=1)  # A failed fetch is tried again the next day, not every hour.
# The competitor positions an opportunity counts: the first two pages of Google.
OPPORTUNITY_POSITION = 20
# Keyword improvement: the brand's query is below the first page (FR-3.7, "ranks weakly").
WEAK_POSITION = 10
GSC_DAYS = 28
# DataForSEO takes a location name. Only these were chosen; other countries show "not available"
# rather than a guess (D-095). Pakistan's location code was not confirmed, so names are used.
LOCATIONS = {
    "PK": "Pakistan", "AE": "United Arab Emirates", "SA": "Saudi Arabia", "GB": "United Kingdom",
    "US": "United States", "CA": "Canada", "AU": "Australia", "IN": "India",
}  # fmt: skip


@dataclass(frozen=True)
class Target:
    domain: str
    competitor_id: UUID | None


def targets(connection: Connection, brand_id: UUID, now: datetime) -> list[Target]:
    """The brand's domain and its tracked competitors whose rows are older than 7 days."""
    rows = connection.execute(
        """
        select d.domain, d.competitor_id from (
          select b.domain, null::uuid as competitor_id from brands b where b.id = %(b)s
          union all
          select c.domain, c.id from competitors c where c.brand_id = %(b)s
            and c.status = 'active' and c.domain is not null
        ) d
        left join keyword_fetches f on f.brand_id = %(b)s and f.provider = 'dataforseo'
          and f.domain = d.domain
        where f.fetched_at is null
          or (f.status = 'succeeded' and f.fetched_at <= %(now)s - %(cache)s)
          or (f.status = 'failed' and f.fetched_at <= %(now)s - %(retry)s)
        order by d.competitor_id nulls first, d.domain
        """,
        {"b": brand_id, "now": now, "cache": CACHE, "retry": RETRY_FAILED},
    ).fetchall()
    return [Target(domain, competitor) for domain, competitor in rows]


def _record(
    connection: Connection, brand_id: UUID, target: Target, ranked: Ranked | None,
    error: str | None, now: datetime,
) -> None:  # fmt: skip
    with connection.transaction():
        if ranked is not None:
            connection.execute(
                "delete from keyword_ranks where brand_id = %s and domain = %s",
                (brand_id, target.domain),
            )
            with connection.cursor() as cursor:
                cursor.executemany(
                    "insert into keyword_ranks (brand_id, domain, competitor_id, keyword, volume, "
                    "intent, position, url, fetched_at) "
                    "values (%s, %s, %s, %s, %s, %s, %s, %s, %s) "
                    "on conflict (brand_id, domain, keyword) do nothing",
                    [
                        (brand_id, target.domain, target.competitor_id, k.keyword, k.volume,
                         k.intent, k.position, k.url, now)
                        for k in ranked.keywords
                    ],
                )  # fmt: skip
        connection.execute(
            """
            insert into keyword_fetches (brand_id, provider, domain, status, error_code, rows,
                                         fetched_at)
            values (%s, 'dataforseo', %s, %s, %s, %s, %s)
            on conflict (brand_id, provider, domain) do update set status = excluded.status,
              error_code = excluded.error_code, rows = excluded.rows,
              fetched_at = excluded.fetched_at
            """,
            (brand_id, target.domain, "failed" if error else "succeeded", error,
             len(ranked.keywords) if ranked else 0, now),
        )  # fmt: skip


def _usage(ranked: Ranked) -> Usage:
    return ranked.usage


def fetch_brand(
    connection: Connection,
    provider: DataForSEO,
    guard: SpendGuard,
    brand_id: UUID,
    *,
    now: datetime | None = None,
) -> int:
    """Fetches the stale domains of one brand. Safe to run again: fresh domains are skipped.
    Returns the number of domains fetched."""
    now = now or datetime.now(UTC)
    brand = connection.execute(
        "select user_id, country from brands where id = %s and archived_at is null", (brand_id,)
    ).fetchone()
    if brand is None:
        return 0
    user_id, country = brand
    location = LOCATIONS.get(country or "")
    if location is None:
        return 0
    fetched = 0
    for target in targets(connection, brand_id, now):
        try:
            ranked: Ranked = guard.paid(
                partial(provider.ranked_keywords, target.domain, country=location),
                usage_of=_usage,
                payer=Payer(user_id, brand_id),
                purpose="keywords",
                provider=provider.provider,
                model=provider.model,
                highest_cost=provider.highest_cost,
            )
        except (SpendCapReachedError, ProviderPausedError):
            log.warning("keywords_paused", brand_id=str(brand_id))
            break  # Every later call would be refused too.
        except ProviderError as error:
            log.warning("keywords_fetch_failed", brand_id=str(brand_id), code=error.code)
            _record(connection, brand_id, target, None, error.code, now)
            continue
        _record(connection, brand_id, target, ranked, None, now)
        fetched += 1
    return fetched


def due_brands(connection: Connection, now: datetime | None = None) -> list[UUID]:
    """Measured brands whose plan shows keyword rows and that have a domain to fetch. A plan
    without keyword rows (Free) never pays for a fetch."""
    now = now or datetime.now(UTC)
    rows = connection.execute(
        "select id, user_id from brands where status = 'active' and archived_at is null "
        "and country = any(%s) order by id",
        (list(LOCATIONS),),
    ).fetchall()
    due = []
    for brand, user in rows:
        if entitlements.load(connection, user).limit("keyword_rows") == 0:
            continue
        if targets(connection, brand, now):
            due.append(brand)
    return due


# Reading --------------------------------------------------------------------------------------

Kind = Literal["opportunity", "improvement"]


@dataclass(frozen=True)
class Row:
    keyword: str
    volume: int | None
    intent: str | None
    competitor: str | None
    their_position: int | None
    our_position: float | None
    url: str | None  # The brand's ranking page, for improvement rows.
    source: Literal["dataforseo", "search_console"]


_OPPORTUNITIES = """
select distinct on (lower(r.keyword)) r.keyword, r.volume, r.intent,
  coalesce(c.name, c.domain) as competitor, r.position as their_position
from keyword_ranks r join competitors c on c.id = r.competitor_id and c.status = 'active'
where r.brand_id = %(b)s and r.competitor_id is not null and r.position <= %(top)s
  and not exists (select from keyword_ranks o where o.brand_id = r.brand_id
                  and o.competitor_id is null and lower(o.keyword) = lower(r.keyword))
order by lower(r.keyword), r.position, r.volume desc nulls last
"""


def opportunities(connection: Connection, brand_id: UUID) -> list[Row]:
    """FR-3.6: keywords a tracked competitor ranks for in Google's top 20 and the brand does not
    rank for at all in its fetched rows, highest volume first."""
    with connection.cursor(row_factory=dict_row) as cursor:
        rows = cursor.execute(
            _OPPORTUNITIES, {"b": brand_id, "top": OPPORTUNITY_POSITION}
        ).fetchall()
    found = [
        Row(r["keyword"], r["volume"], r["intent"], r["competitor"], r["their_position"],
            None, None, "dataforseo")
        for r in rows
    ]  # fmt: skip
    return sorted(found, key=lambda r: (-(r.volume or -1), r.their_position or 0, r.keyword))


_IMPROVEMENT = """
with q as (
  select query, sum(impressions) as impressions,
    sum(position * impressions) / nullif(sum(impressions), 0) as position
  from gsc_metrics where brand_id = %(b)s and date > %(since)s and position is not null
  group by query
), top_page as (
  select distinct on (query) query, page from gsc_metrics
  where brand_id = %(b)s and date > %(since)s group by query, page
  order by query, sum(impressions) desc, page
)
select q.query, q.impressions, round(q.position, 1)::float as position, p.page,
  (select r.volume from keyword_ranks r where r.brand_id = %(b)s and r.competitor_id is null
     and lower(r.keyword) = lower(q.query) limit 1) as volume
from q join top_page p using (query)
where q.position > %(weak)s and q.impressions > 0
order by q.impressions desc, q.query
"""


def improvement(connection: Connection, brand_id: UUID, today: datetime) -> list[Row]:
    """FR-3.7: the brand's Search Console queries of the last 28 days whose average position
    (weighted by impressions) is below the first page. Volume only where the provider has it."""
    since = (today - timedelta(days=GSC_DAYS)).date()
    with connection.cursor(row_factory=dict_row) as cursor:
        rows = cursor.execute(
            _IMPROVEMENT, {"b": brand_id, "since": since, "weak": WEAK_POSITION}
        ).fetchall()
    return [
        Row(r["query"][:200], r["volume"], None, None, None, r["position"], r["page"],
            "search_console")
        for r in rows
    ]  # fmt: skip


def matching(rows: Iterable[Row], text: str) -> list[Row]:
    """The search box: keywords or competitors containing the text, case ignored."""
    needle = text.casefold().strip()
    if not needle:
        return list(rows)
    return [
        r for r in rows
        if needle in r.keyword.casefold() or needle in (r.competitor or "").casefold()
    ]  # fmt: skip
