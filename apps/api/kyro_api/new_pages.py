"""New competitor pages: the daily sitemap diff, its section on the Competitors page and its email
alert (FR-3.5, BR-9, FT-16, D-096)."""

from datetime import UTC, datetime, timedelta
from typing import Any, Literal
from uuid import UUID

import psycopg
import structlog
from fastapi import APIRouter
from psycopg.rows import dict_row
from pydantic import BaseModel

from kyro_api import entitlements, mail
from kyro_api.auth import CurrentUser
from kyro_api.brands import OwnBrand, limits
from kyro_api.crawler.network import Fetcher
from kyro_api.crawler.sitemaps import SitemapUnreadable, read
from kyro_api.db import Database, user_transaction
from kyro_api.errors import responses

router = APIRouter(prefix="/api/brands/{brand_id}", tags=["competitors"])
log = structlog.stdlib.get_logger(__name__)
Connection = psycopg.Connection[Any]

FEATURE = "new_competitor_pages"
SWITCH = "alert_new_competitor_page"
KIND = "new_competitor_pages"
EVERY = timedelta(hours=20)  # Daily, with room for the hourly planner's drift.
SHOWN_DAYS = 30
EMAIL_ROWS = 20


def due_brands(connection: Connection, now: datetime) -> list[UUID]:
    """Active brands on a plan with the feature and an active competitor not checked today."""
    rows = connection.execute(
        """
        select distinct b.id, b.user_id from brands b
        join competitors c on c.brand_id = b.id and c.status = 'active'
        left join sitemap_checks s on s.brand_id = b.id and s.competitor_id = c.id
        where b.status = 'active' and b.archived_at is null
          and (s.checked_at is null or s.checked_at <= %s)
        order by b.id
        """,
        (now - EVERY,),
    ).fetchall()
    return [brand for brand, user in rows if entitlements.load(connection, user).allows(FEATURE)]


def _record(connection: Connection, brand: UUID, competitor: UUID, **values: Any) -> None:
    connection.execute(
        """
        insert into sitemap_checks (brand_id, competitor_id, status, error_code, urls, new_urls,
                                    truncated, checked_at)
        values (%(b)s, %(c)s, %(status)s, %(error)s, %(urls)s, %(new)s, %(truncated)s, %(now)s)
        on conflict (brand_id, competitor_id) do update set status = excluded.status,
          error_code = excluded.error_code, urls = excluded.urls, new_urls = excluded.new_urls,
          truncated = excluded.truncated, checked_at = excluded.checked_at
        """,
        {"b": brand, "c": competitor, "error": None, "urls": 0, "new": 0, "truncated": False}
        | values,
    )


def check_brand(
    connection: Connection, fetcher: Fetcher, brand: UUID, *, now: datetime | None = None
) -> int:
    """Diffs each due competitor's sitemap. Returns the new pages found; safe to run again. The
    first check of a competitor is its baseline. One email per brand and day, if any page is new
    and the alert switch is on."""
    now = now or datetime.now(UTC)
    found = connection.execute(
        "select user_id from brands where id = %s and status = 'active'", (brand,)
    ).fetchone()
    if found is None or not entitlements.load(connection, found[0]).allows(FEATURE):
        return 0
    competitors = connection.execute(
        """
        select c.id, c.domain from competitors c
        left join sitemap_checks s on s.brand_id = c.brand_id and s.competitor_id = c.id
        where c.brand_id = %s and c.status = 'active'
          and (s.checked_at is null or s.checked_at <= %s)
        """,
        (brand, now - EVERY),
    ).fetchall()
    new_total = 0
    for competitor, domain in competitors:
        try:
            sitemap = read(fetcher, domain)
        except SitemapUnreadable as error:
            # FR-3.5: the competitor is skipped and the reason logged.
            log.info("sitemap_skipped", brand_id=str(brand), reason=error.code)
            _record(connection, brand, competitor, status="skipped", error=error.code, now=now)
            continue
        except Exception:
            log.exception("sitemap_failed", brand_id=str(brand))
            _record(connection, brand, competitor, status="skipped", error="fetch_failed", now=now)
            continue
        with connection.transaction():
            first = not connection.execute(
                "select exists (select from competitor_pages_seen where brand_id = %s "
                "and competitor_id = %s)",
                (brand, competitor),
            ).fetchone()[0]  # type: ignore[index]
            # An incomplete list is recorded but announces nothing: a later, fuller read would
            # otherwise call old pages new (D-096).
            quiet = first or sitemap.truncated
            added = 0
            if sitemap.urls:
                with connection.cursor() as cursor:
                    cursor.executemany(
                        "insert into competitor_pages_seen (brand_id, competitor_id, url, "
                        "baseline, first_seen_at) values (%s, %s, %s, %s, %s) "
                        "on conflict do nothing returning url",
                        [(brand, competitor, url, quiet, now) for url in sitemap.urls],
                        returning=True,
                    )
                    while True:
                        added += len(cursor.fetchall())
                        if not cursor.nextset():
                            break
            new = 0 if quiet else added
            _record(connection, brand, competitor, status="succeeded", urls=len(sitemap.urls),
                    new=new, truncated=sitemap.truncated, now=now)  # fmt: skip
            # Queued with the pages it reports, so a crash later in the loop cannot lose it.
            if new and _alert_on(connection, found[0]):
                mail.queue(connection, found[0], KIND, ref(brand, now))
        new_total += new
    return new_total


def ref(brand: UUID, now: datetime) -> str:
    """One email per brand and check: every page a check finds has the check's time, to the
    hour, and checks are 20 hours apart."""
    return f"{brand}:{now.astimezone(UTC):%Y-%m-%dT%H}"


def _alert_on(connection: Connection, user: UUID) -> bool:
    row = connection.execute(
        f"select {SWITCH}, undeliverable from notification_preferences where user_id = %s",  # noqa: S608 - fixed name
        (user,),
    ).fetchone()
    return row is None or (row[0] is not False and row[1] is None)


# The section on the Competitors page ------------------------------------------------------------


class NewPage(BaseModel):
    url: str
    competitor: str
    first_seen_at: datetime


class SitemapStatus(BaseModel):
    competitor: str
    status: Literal["succeeded", "skipped", "not_checked"]
    reason: str | None  # Plain words for a skipped sitemap.
    checked_at: datetime | None


class NewPages(BaseModel):
    pages: list[NewPage]  # Found in the last 30 days, newest first.
    sitemaps: list[SitemapStatus]
    data_as_of: datetime | None


REASONS = {
    "robots_unreachable": "Its robots.txt could not be read, so Kyro reads only its home page.",
    "no_sitemap": "No sitemap was found.",
    "invalid_sitemap": "Its sitemap could not be read.",
    "blocked_by_robots": "Its robots.txt does not let Kyro read the sitemap.",
    "fetch_failed": "Its site could not be reached.",
}


@router.get(
    "/new-competitor-pages",
    operation_id="getNewCompetitorPages",
    responses=responses(401, 402, 403, 404),
)
def get_new_pages(brand: OwnBrand, user: CurrentUser, connection: Database) -> NewPages:
    limits(connection, user).require(FEATURE)
    since = datetime.now(UTC) - timedelta(days=SHOWN_DAYS)
    with user_transaction(connection, user), connection.cursor(row_factory=dict_row) as cursor:
        pages = cursor.execute(
            """
            select p.url, coalesce(c.name, c.domain) as competitor, p.first_seen_at
            from competitor_pages_seen p join competitors c on c.id = p.competitor_id
            where p.brand_id = %s and not p.baseline and p.first_seen_at > %s
              and c.status = 'active'
            order by p.first_seen_at desc, p.url limit 200
            """,
            (brand.id, since),
        ).fetchall()
        checks = cursor.execute(
            """
            select coalesce(c.name, c.domain) as competitor, s.status, s.error_code, s.checked_at
            from competitors c left join sitemap_checks s on s.competitor_id = c.id
            where c.brand_id = %s and c.status = 'active' order by c.created_at
            """,
            (brand.id,),
        ).fetchall()
    statuses = [
        SitemapStatus(
            competitor=c["competitor"], status=c["status"] or "not_checked",
            reason=REASONS.get(c["error_code"] or ""), checked_at=c["checked_at"],
        )
        for c in checks
    ]  # fmt: skip
    times = [s.checked_at for s in statuses if s.checked_at]
    return NewPages(
        pages=[NewPage(**p) for p in pages],
        sitemaps=statuses,
        data_as_of=max(times) if times else None,
    )


def compose(
    connection: Connection, user: UUID, key: str, site: str
) -> tuple[str, list[str]] | None:
    """The alert's subject and lines, from the stored pages; None when nothing is left to say
    (the feature, the switch or the competitor went away since it was queued)."""
    brand_text, _, hour = key.partition(":")
    found = connection.execute(
        "select id, name, domain from brands where id::text = %s and user_id = %s "
        "and status = 'active'",
        (brand_text, user),
    ).fetchone()
    if found is None or not _alert_on(connection, user):
        return None
    if not entitlements.load(connection, user).allows(FEATURE):
        return None
    brand, name, domain = found
    rows = connection.execute(
        """
        select coalesce(c.name, c.domain), p.url from competitor_pages_seen p
        join competitors c on c.id = p.competitor_id and c.status = 'active'
        where p.brand_id = %s and not p.baseline
          and to_char(p.first_seen_at at time zone 'UTC', 'YYYY-MM-DD"T"HH24') = %s
        order by c.name, p.url
        """,
        (brand, hour),
    ).fetchall()
    if not rows:
        return None
    lines = [
        f"Kyro found {len(rows)} new {'page' if len(rows) == 1 else 'pages'} in your competitors' "
        f"sitemaps for {name or domain}:",
        "",
        *[f"- {competitor}: {url}" for competitor, url in rows[:EMAIL_ROWS]],
    ]
    if len(rows) > EMAIL_ROWS:
        lines.append(f"- and {len(rows) - EMAIL_ROWS} more")
    lines += [
        "",
        "A page in a sitemap is not proof that AI assistants will cite it. Kyro shows what "
        "changed so you can decide whether to answer it.",
        "",
        f"See them: {site}/competitors#new-pages",
    ]
    subject = f"New competitor pages for {name or domain}"
    return subject, lines
