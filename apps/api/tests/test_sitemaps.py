"""Reading competitor sitemaps for the daily diff, against made-up sites held in memory
(FR-3.5, D-096)."""

import gzip
from typing import Any

import pytest
from kyro_api.crawler.network import FetchError, Page
from kyro_api.crawler.sitemaps import MAX_URLS, SitemapUnreadable, on_site, read
from test_crawl import FakeFetcher


class BytesFetcher(FakeFetcher):
    """Answers some addresses with raw bytes, such as a gzip file."""

    def __init__(self, pages: dict[str, Any], raw: dict[str, bytes]) -> None:
        super().__init__(pages)
        self.raw = raw

    def get(self, url: str, **kwargs: Any) -> Page:
        if url in self.raw:
            return Page(url, 200, {}, self.raw[url])
        return super().get(url, **kwargs)


def urlset(*urls: str) -> str:
    body = "".join(f"<url><loc>{u}</loc><lastmod>2026-12-01</lastmod></url>" for u in urls)
    return f'<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{body}</urlset>'


def index(*files: str) -> str:
    body = "".join(f"<sitemap><loc>{f}</loc></sitemap>" for f in files)
    return f'<?xml version="1.0"?><sitemapindex xmlns="x">{body}</sitemapindex>'


def test_reads_the_sitemap_named_in_robots_and_follows_an_index() -> None:
    fetcher = FakeFetcher({
        "https://rival.example/robots.txt": "User-agent: *\nSitemap: https://rival.example/i.xml\n",
        "https://rival.example/i.xml": index("https://rival.example/a.xml",
                                             "https://elsewhere.example/b.xml"),
        "https://rival.example/a.xml": urlset(
            "https://rival.example/", "https://www.rival.example/tax?x=1&amp;y=2",
            "https://blog.rival.example/post", "https://other.example/page",
            "https://rival.example/",
        ),
    })  # fmt: skip
    found = read(fetcher, "rival.example")
    assert found.urls == [
        "https://rival.example/",
        "https://www.rival.example/tax?x=1&y=2",
        "https://blog.rival.example/post",
    ]
    assert not found.truncated
    assert "https://elsewhere.example/b.xml" not in fetcher.requests


def test_falls_back_to_sitemap_xml_and_reads_gzip() -> None:
    zipped = gzip.compress(urlset("https://rival.example/new").encode())
    fetcher = BytesFetcher(
        {"https://rival.example/robots.txt": "User-agent: *\n"},
        {"https://rival.example/sitemap.xml": zipped},
    )
    assert read(fetcher, "rival.example").urls == ["https://rival.example/new"]


@pytest.mark.parametrize(
    ("pages", "code"),
    [
        ({"https://rival.example/robots.txt": FetchError("timeout")}, "robots_unreachable"),
        ({"https://rival.example/robots.txt": 404}, "no_sitemap"),
        (  # A "not found" page sent with status 200.
            {"https://rival.example/robots.txt": 404,
             "https://rival.example/sitemap.xml": "<html>Not found</html>"},
            "no_sitemap",
        ),
        (
            {"https://rival.example/robots.txt": 404,
             "https://rival.example/sitemap.xml": '<?xml version="1.0"?><rss></rss>'},
            "invalid_sitemap",
        ),
        (
            {"https://rival.example/robots.txt": "User-agent: KyroBot\nDisallow: /sitemap\n"},
            "blocked_by_robots",
        ),
    ],
)  # fmt: skip
def test_unreadable_sitemaps_say_why(pages: dict[str, object], code: str) -> None:
    with pytest.raises(SitemapUnreadable) as raised:
        read(FakeFetcher(pages), "rival.example")
    assert raised.value.code == code


def test_a_huge_sitemap_is_cut_and_says_so() -> None:
    urls = [f"https://rival.example/p{n}" for n in range(MAX_URLS + 10)]
    fetcher = FakeFetcher({
        "https://rival.example/robots.txt": 404,
        "https://rival.example/sitemap.xml": urlset(*urls),
    })  # fmt: skip
    found = read(fetcher, "rival.example")
    assert len(found.urls) == MAX_URLS
    assert found.truncated


def test_a_gzip_bomb_is_refused() -> None:
    bomb = gzip.compress(b"<urlset>" + b" " * 30_000_000)
    fetcher = BytesFetcher(
        {"https://rival.example/robots.txt": 404}, {"https://rival.example/sitemap.xml": bomb}
    )
    with pytest.raises(SitemapUnreadable):
        read(fetcher, "rival.example")


def test_only_the_competitors_own_site_counts() -> None:
    assert on_site("https://shop.rival.example/x", "rival.example")
    assert not on_site("https://notrival.example/x", "rival.example")
    assert not on_site("ftp://rival.example/x", "rival.example")
    assert not on_site("https://rival.example.evil.test/x", "rival.example")


def test_unread_index_files_mark_the_list_incomplete() -> None:
    files = [f"https://rival.example/s{n}.xml" for n in range(10)]
    pages: dict[str, Any] = {"https://rival.example/robots.txt": 404,
                             "https://rival.example/sitemap.xml": index(*files)}  # fmt: skip
    pages.update({f: urlset(f"https://rival.example/p{n}") for n, f in enumerate(files)})
    found = read(FakeFetcher(pages), "rival.example")
    assert found.truncated
    assert 0 < len(found.urls) < len(files)


def test_an_origin_whose_robots_failed_is_not_read() -> None:
    fetcher = FakeFetcher({
        "https://rival.example/robots.txt": "Sitemap: https://cdn.rival.example/s.xml\n",
        "https://cdn.rival.example/robots.txt": 503,
        "https://cdn.rival.example/s.xml": urlset("https://rival.example/x"),
    })  # fmt: skip
    with pytest.raises(SitemapUnreadable):
        read(fetcher, "rival.example")
    assert "https://cdn.rival.example/s.xml" not in fetcher.requests
