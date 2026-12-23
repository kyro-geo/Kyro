"""Reading a competitor's sitemap for the daily diff (FR-3.5, BR-9, D-096).

The same SSRF-safe fetcher as the crawler is used, robots.txt is respected, and only addresses on
the competitor's own site are followed. The XML is never parsed as a document: page addresses are
taken from `<loc>` elements with a bounded pattern, so entity tricks and huge trees do no harm.
"""

import html
import re
import zlib
from dataclasses import dataclass
from typing import Literal
from urllib.parse import urlsplit

from kyro_api.crawler.crawl import host_key
from kyro_api.crawler.network import Fetcher, FetchError
from kyro_api.crawler.robots import Robots

SitemapError = Literal[
    "robots_unreachable",  # Kyro reads only the home page of such a site (FR-1.9).
    "no_sitemap",
    "invalid_sitemap",
    "blocked_by_robots",
]

MAX_FILES = 6  # The robots.txt sitemaps or /sitemap.xml, and the files an index lists.
MAX_URLS = 5000  # Per competitor and check: enough for a small business site.
MAX_SITEMAP_BYTES = 5_000_000
MAX_UNZIPPED_BYTES = 20_000_000
_LOC = re.compile(rb"<loc>\s*([^<\s]{1,2048})\s*</loc>", re.IGNORECASE)
_INDEX = re.compile(rb"<(?:[a-z0-9]+:)?sitemapindex[\s>]", re.IGNORECASE)
_URLSET = re.compile(rb"<(?:[a-z0-9]+:)?urlset[\s>]", re.IGNORECASE)


class SitemapUnreadable(Exception):
    def __init__(self, code: SitemapError) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class Sitemap:
    urls: list[str]  # Page addresses on the competitor's site, in the order found, no repeats.
    truncated: bool  # More than MAX_URLS were listed, or index files were left unread.


def on_site(url: str, domain: str) -> bool:
    parts = urlsplit(url)
    host = host_key(parts.hostname or "")
    site = host_key(domain)
    return parts.scheme in ("http", "https") and (host == site or host.endswith(f".{site}"))


def _unzip(body: bytes) -> bytes:
    if not body.startswith(b"\x1f\x8b"):
        return body
    inflater = zlib.decompressobj(16 + zlib.MAX_WBITS)
    try:
        out = inflater.decompress(body, MAX_UNZIPPED_BYTES)
    except zlib.error:
        raise SitemapUnreadable("invalid_sitemap") from None
    if inflater.unconsumed_tail:  # A bomb, or a sitemap far larger than a business needs.
        raise SitemapUnreadable("invalid_sitemap")
    return out


def read(fetcher: Fetcher, domain: str) -> Sitemap:
    """The page addresses in the site's sitemaps, or SitemapUnreadable with the reason."""
    home = f"https://{domain}/"
    robots = Robots(fetcher)
    rules = robots.rules(home)
    if not rules.reachable:
        raise SitemapUnreadable("robots_unreachable")
    listed = list(rules.parser.sitemaps) if rules.parser else []
    queue = [u for u in listed if on_site(u, domain)] or [
        f"https://{domain}/sitemap.xml",
        f"https://{domain}/sitemap_index.xml",
    ]
    seen_files: set[str] = set()
    urls: dict[str, None] = {}
    truncated = False
    read_any = blocked = invalid = False
    while queue and len(seen_files) < MAX_FILES:
        file = queue.pop(0)
        if file in seen_files:
            continue
        seen_files.add(file)
        file_rules = robots.rules(file)
        if not file_rules.reachable:
            continue  # FR-1.9: an origin whose robots.txt failed is not read beyond its home.
        if not file_rules.allows(file):
            blocked = True
            continue
        try:
            page = fetcher.get(
                file,
                allow=lambda url: on_site(url, domain),
                accept="application/xml,text/xml,*/*;q=0.5",
                max_bytes=MAX_SITEMAP_BYTES,
            )
        except FetchError:
            continue
        if page.status != 200:
            continue
        body = _unzip(page.body)
        locs = [html.unescape(m.decode("utf-8", "replace")) for m in _LOC.findall(body)]
        if _INDEX.search(body):
            read_any = True
            queue.extend(u for u in locs if on_site(u, domain) and u not in seen_files)
        elif _URLSET.search(body):
            read_any = True
            for url in locs:
                if not on_site(url, domain):
                    continue
                if len(urls) >= MAX_URLS:
                    truncated = True
                    break
                urls[url] = None
        elif body.lstrip()[:5].lower() in (b"<?xml", b"<urls", b"<site"):
            invalid = True  # XML, but not a sitemap: the other files may still be good.
        # Anything else is usually a "not found" page sent with status 200.
    if queue:
        truncated = True  # Files left unread: the list is incomplete.
    if not read_any:
        if blocked:
            raise SitemapUnreadable("blocked_by_robots")
        raise SitemapUnreadable("invalid_sitemap" if invalid else "no_sitemap")
    return Sitemap(list(urls), truncated)
