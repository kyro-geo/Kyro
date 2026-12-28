"""What the background jobs do. Each can run twice and continues after a crash."""

from collections.abc import Callable
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID

import psycopg
import structlog
from psycopg.rows import dict_row

from kyro_api.crawler.crawl import Crawl, Report
from kyro_api.crawler.detect import detect
from kyro_api.crawler.embed import Embedder
from kyro_api.crawler.network import Fetcher
from kyro_api.crawler.progress import Tell, silent, teller
from kyro_api.crawler.readiness import Profile, assess
from kyro_api.crawler.store import load_site, save_crawl, save_readiness
from kyro_api.db import only_one

log = structlog.stdlib.get_logger(__name__)
Connection = psycopg.Connection[Any]


def read_site(domain: str, page_limit: int, tell: Tell = silent) -> Report:
    def on_page(read: int, known: int, url: str) -> None:
        tell("reading", read, known, urlsplit(url).path)

    return Crawl(Fetcher(), max_pages=page_limit, on_page=on_page).run(domain)


def crawl(
    connection: Connection,
    crawl_id: UUID,
    embed: Callable[[], Embedder],
    read: Callable[[str, int, Tell], Report] = read_site,
) -> None:
    with only_one(connection, crawl_id) as mine:
        if not mine:
            return
        row = connection.execute(
            """
            update crawls c set status = 'running', started_at = now() from brands b
            where c.id = %s and b.id = c.brand_id and c.status in ('queued', 'running')
            returning c.brand_id, c.competitor_id,
              coalesce((select k.domain from competitors k
                        where k.brand_id = c.brand_id and k.id = c.competitor_id), b.domain),
              c.page_limit
            """,
            (crawl_id,),
        ).fetchone()
        if row is None:
            return
        brand_id, competitor_id, domain, page_limit = row
        tell = teller(crawl_id)
        tell("starting", 0, 0, None)
        try:
            # A competitor's site is read with the same rules as the brand's: robots.txt under
            # Kyro's own user agent and the network guard (BR-4).
            report = read(domain, page_limit, tell)
            if report.pages:
                save_crawl(connection, brand_id, crawl_id, report, embed(), competitor_id, tell)
                if competitor_id is None:
                    _fill_profile(connection, brand_id, report, domain)
        except Exception:
            # The customer sees that it stopped and can start again.
            _finish(connection, crawl_id, "failed", "internal_error")
            raise
        if not report.pages:
            _finish(connection, crawl_id, "failed", report.error or "unreachable")
            return
        partial = report.stopped_early or not report.robots_reachable
        _finish(connection, crawl_id, "partial" if partial else "succeeded", None)
    if competitor_id is None:
        readiness(connection, brand_id, embed)


def _finish(connection: Connection, crawl_id: UUID, status: str, error: str | None) -> None:
    connection.execute(
        "update crawls set status = %s, error_code = %s, finished_at = now() where id = %s",
        (status, error, crawl_id),
    )
    log.info("crawl_finished", status=status, error_code=error)


def _fill_profile(connection: Connection, brand_id: UUID, report: Report, domain: str) -> None:
    """Only empty fields: what the owner has written stays."""
    found = detect([page.content for page in report.pages], domain)
    connection.execute(
        "update brands set name = coalesce(name, %s), category = coalesce(category, %s), "
        "city = coalesce(city, %s), country = coalesce(country, %s) where id = %s",
        (found.name, found.category, found.city, found.country, brand_id),
    )


def readiness(connection: Connection, brand_id: UUID, embed: Callable[[], Embedder]) -> None:
    """Needs the profile and the questions, so before the owner confirms them it does nothing."""
    with connection.cursor(row_factory=dict_row) as cursor:
        brand = cursor.execute(
            """
            select b.name, b.category, b.city, b.aliases, c.id as crawl_id,
              array(select text from prompts where brand_id = b.id
                    and status in ('suggested', 'active') order by created_at, id) as questions
            from brands b join lateral (
              select id from crawls where brand_id = b.id and competitor_id is null
                and status in ('succeeded', 'partial') order by created_at desc limit 1
            ) c on true where b.id = %s
            """,
            (brand_id,),
        ).fetchone()
    if not (brand and brand["name"] and brand["category"] and brand["questions"]):
        return
    profile = Profile(
        brand["name"], brand["category"], brand["city"] or "", tuple(brand["aliases"])
    )
    site = load_site(connection, brand_id, brand["crawl_id"])
    if site.pages:
        report = assess(site, profile, brand["questions"], embed())
        save_readiness(connection, brand_id, brand["crawl_id"], report)
