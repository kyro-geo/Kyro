"""Reads up to a number of pages of one site, breadth first (FR-1.1, FR-1.2, FR-1.9)."""

import re
import threading
import time
from collections.abc import Callable
from concurrent.futures import Future, ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Literal
from urllib.parse import urlsplit

from kyro_api.crawler.extract import Content, extract, normal_link
from kyro_api.crawler.network import Fetcher, FetchError, Page, public_url
from kyro_api.crawler.robots import SEARCH_BOTS, Robots

MIN_DELAY_SECONDS = 0.5
MAX_DELAY_SECONDS = 5.0
# Requests still start MIN_DELAY_SECONDS apart; a slow page no longer holds up the next (D-145).
READERS = 4
MAX_CRAWL_SECONDS = 240.0  # Leaves time for the questions within 10 minutes.
MAX_REPORTED = 200
HTML_TYPES = ("text/html", "application/xhtml+xml")

# With few pages to read, the ones that say who the business is come first.
_KEY_PAGES = re.compile(
    r"about|contact|service|product|pricing|price|faq|location|team|our-|who-we|what-we", re.I
)

CrawlError = Literal["unreachable", "robots_blocked", "not_html", "http_error"]


@dataclass(frozen=True)
class CrawledPage:
    content: Content
    status: int
    depth: int


@dataclass
class Report:
    site: str = ""  # The host that answered, which can differ from the one typed.
    pages: list[CrawledPage] = field(default_factory=list)
    skipped: dict[str, str] = field(default_factory=dict)  # Address and reason.
    excluded: list[str] = field(default_factory=list)  # Closed by robots.txt (BR-4).
    gone: list[str] = field(default_factory=list)
    robots_reachable: bool = True
    blocked_bots: list[str] = field(default_factory=list)
    has_llms_txt: bool = False
    stopped_early: bool = False
    error: CrawlError | None = None


def host_key(host: str) -> str:
    return host.lower().removeprefix("www.")


def url_host(url: str) -> str:
    return urlsplit(url).hostname or ""


def site_domain(raw: str) -> str:
    """The domain of an address typed by a person, without "www.", or FetchError."""
    raw = raw.strip()
    if "://" not in raw:
        raw = f"https://{raw}"
    domain = host_key(url_host(public_url(raw)))
    if "." not in domain:
        raise FetchError("invalid_url")
    return domain


class Crawl:
    def __init__(
        self,
        fetcher: Fetcher,
        *,
        max_pages: int,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
        on_page: Callable[[int, int, str], None] = lambda *_: None,
    ) -> None:
        """`on_page` hears the pages read, the pages known so far and the address read last."""
        self._fetcher = fetcher
        self._robots = Robots(fetcher)
        self._max_pages = max_pages
        self._sleep = sleep
        self._clock = clock
        self._on_page = on_page
        self._lock = threading.Lock()
        self.report = Report()

    def run(self, domain: str) -> Report:
        report = self.report
        end = self._clock() + MAX_CRAWL_SECONDS
        home = self._home(domain)
        if home is None:
            return report
        report.site = url_host(home.url)
        rules = self._robots.rules(home.url)
        report.robots_reachable = rules.reachable
        report.blocked_bots = [bot for bot in SEARCH_BOTS if not rules.allows(home.url, bot)]
        queued = {home.url}
        queue: list[tuple[int, bool, int, str]] = []
        self._store(home, 0, queue, queued)
        if not rules.reachable:
            return report  # FR-1.9: only the home page.

        delay = min(max(rules.delay, MIN_DELAY_SECONDS), MAX_DELAY_SECONDS)
        report.has_llms_txt = self._has_llms_txt(home.url, delay)
        # A site that asks for more time between requests gets one request at a time.
        readers = READERS if delay <= MIN_DELAY_SECONDS else 1
        with ThreadPoolExecutor(readers) as pool:
            while queue and len(report.pages) < self._max_pages and not report.stopped_early:
                # Breadth first: nearest level, then pages about the business, then document order.
                queue.sort()
                reading: list[tuple[str, int, Future[Page]]] = []
                room = min(readers, self._max_pages - len(report.pages))
                while queue and len(reading) < room:
                    if self._clock() > end:
                        report.stopped_early = True
                        break
                    depth, _, _, url = queue.pop()
                    if not self._robots.rules(url).allows(url):
                        self._exclude(url)
                        continue
                    self._sleep(delay)
                    reading.append((url, -depth, pool.submit(self._read, url)))
                # In the order they were asked, so the same site gives the same report.
                for url, depth, answer in reading:
                    try:
                        page = answer.result()
                    except FetchError as error:
                        self._skip(url, error.code)
                        continue
                    if page.url != url and page.url in queued:
                        continue
                    queued.add(page.url)
                    if self._usable(page):
                        self._store(page, depth, queue, queued)
        return report

    def _read(self, url: str) -> Page:
        return self._fetcher.get(url, allow=self._allowed_on_site, accept="text/html")

    def _home(self, domain: str) -> Page | None:
        for url in (f"https://{domain}/", f"https://www.{domain}/", f"http://{domain}/"):
            try:
                # The home page may lead to another domain, for example after a change of name.
                page = self._fetcher.get(url, allow=self._allowed, accept="text/html")
            except FetchError as error:
                if error.code == "not_allowed":
                    self.report.error = "robots_blocked"
                    return None
                continue
            if page.status >= 400:
                self.report.error = "http_error"
                return None
            if not is_html(page):
                self.report.error = "not_html"
                return None
            return page
        self.report.error = "unreachable"
        return None

    def _allowed(self, url: str) -> bool:
        if self._robots.rules(url).allows(url):
            return True
        self._exclude(url)
        return False

    def _allowed_on_site(self, url: str) -> bool:
        return host_key(url_host(url)) == host_key(self.report.site) and self._allowed(url)

    def _usable(self, page: Page) -> bool:
        if page.status in (404, 410):
            self.report.gone.append(page.url)
        if page.status != 200:
            self._skip(page.url, f"http_{page.status}")
            return False
        if not is_html(page):
            self._skip(page.url, "not_html")
            return False
        return True

    def _store(
        self, page: Page, depth: int, queue: list[tuple[int, bool, int, str]], queued: set[str]
    ) -> None:
        content = extract(
            page.url,
            page.body,
            page.headers.get("content-type", ""),
            page.headers.get("x-robots-tag", ""),
        )
        known = {stored.content.content_hash for stored in self.report.pages}
        if content.word_count and content.content_hash in known:
            self._skip(page.url, "duplicate")
            return
        self.report.pages.append(CrawledPage(content, page.status, depth))
        for link in content.links:
            if link in queued or host_key(url_host(link)) != host_key(self.report.site):
                continue
            queued.add(link)
            queue.append((-(depth + 1), bool(_KEY_PAGES.search(link)), -len(queued), link))
        read = len(self.report.pages)
        self._on_page(read, min(self._max_pages, read + len(queue)), page.url)

    def _has_llms_txt(self, home: str, delay: float) -> bool:
        url = normal_link(home, "/llms.txt")
        if url is None or not self._robots.rules(url).allows(url):
            return False
        self._sleep(delay)
        try:
            page = self._fetcher.get(url, allow=self._allowed_on_site, max_bytes=500_000)
        except FetchError:
            return False
        return page.status == 200 and page.headers.get("content-type", "").startswith("text/plain")

    def _exclude(self, url: str) -> None:
        path = urlsplit(url).path
        with self._lock:  # Redirects are checked by the readers.
            if path not in self.report.excluded and len(self.report.excluded) < MAX_REPORTED:
                self.report.excluded.append(path)

    def _skip(self, url: str, reason: str) -> None:
        if len(self.report.skipped) < MAX_REPORTED:
            self.report.skipped[url] = reason


def is_html(page: Page) -> bool:
    return page.headers.get("content-type", "text/html").split(";")[0].strip().lower() in HTML_TYPES
