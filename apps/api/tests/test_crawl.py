"""The crawler, against made-up sites held in memory."""

import threading
import time
from collections.abc import Callable
from typing import Any
from urllib.parse import urlsplit

import pytest
from kyro_api.crawler.crawl import Crawl, Report, site_domain
from kyro_api.crawler.network import Fetcher, FetchError, Page

WORDS = "word " * 20


class FakeFetcher(Fetcher):
    def __init__(self, pages: dict[str, Any]) -> None:
        super().__init__()
        self.pages = pages
        self.requests: list[str] = []

    def get(self, url: str, *, allow: Callable[[str], bool] = lambda _: True, **_: Any) -> Page:
        for _hop in range(6):
            if not allow(url):
                raise FetchError("not_allowed")
            self.requests.append(url)
            answer = self.pages.get(url, 404)
            if isinstance(answer, FetchError):
                raise answer
            if isinstance(answer, int):
                return Page(url, answer, {}, b"")
            if answer.startswith("->"):
                url = answer[2:]
                continue
            kind = "text/plain" if urlsplit(url).path.endswith(".txt") else "text/html"
            return Page(url, 200, {"content-type": kind}, answer.encode())
        raise FetchError("too_many_redirects")


def links(*paths: str, text: str = WORDS) -> str:
    return f"<p>{text}</p>" + "".join(f'<a href="{path}">x</a>' for path in paths)


def crawl(pages: dict[str, Any], max_pages: int = 10) -> tuple[Report, FakeFetcher]:
    fetcher = FakeFetcher(pages)
    return Crawl(fetcher, max_pages=max_pages, sleep=lambda _: None).run("a.example"), fetcher


def paths(report: Report) -> list[str]:
    return [urlsplit(page.content.url).path for page in report.pages]


def test_reads_breadth_first_up_to_the_limit() -> None:
    """BR-T01 with the limit of Free."""
    pages = {"https://a.example/": links("/one", "/contact", "https://other.example/")}
    pages["https://a.example/one"] = links("/deep", text=f"{WORDS} one")
    pages["https://a.example/contact"] = links(*(f"/p{n}" for n in range(20)), text="contact")
    pages |= {f"https://a.example/p{n}": links(text=f"page {n}") for n in range(20)}
    pages["https://a.example/deep"] = links(text="deep")
    report, fetcher = crawl(pages)
    assert len(report.pages) == 10
    assert paths(report)[:3] == ["/", "/contact", "/one"]
    assert [page.depth for page in report.pages] == [0, 1, 1, *[2] * 7]
    assert not any("other.example" in url for url in fetcher.requests)


def test_never_requests_what_robots_txt_closes() -> None:
    """UT-11, BR-T02."""
    robots = (
        "User-agent: *\nDisallow: /\n\nUser-agent: KyroBot\nDisallow: /private\nDisallow: /*?s="
    )
    pages = {
        "https://a.example/robots.txt": robots,
        "https://a.example/": links("/private/a", "/open", "/find?s=x", "/moved"),
        "https://a.example/open": links(text="open"),
        "https://a.example/moved": "->https://a.example/private/b",
    }
    report, fetcher = crawl(pages)
    assert paths(report) == ["/", "/open"]
    assert report.excluded == ["/private/a", "/find", "/private/b"]
    assert not any("private" in url or "s=" in url for url in fetcher.requests)
    assert report.blocked_bots == [
        "OAI-SearchBot",
        "PerplexityBot",
        "Claude-SearchBot",
        "Googlebot",
    ]


def test_a_closed_site_is_not_read() -> None:
    report, fetcher = crawl(
        {"https://a.example/robots.txt": "User-agent: *\nDisallow: /", "https://a.example/": "x"}
    )
    assert (report.error, report.pages) == ("robots_blocked", [])
    assert fetcher.requests == ["https://a.example/robots.txt"]


@pytest.mark.parametrize("answer", [503, FetchError("timeout")])
def test_only_the_home_page_when_robots_txt_cannot_be_read(answer: Any) -> None:
    report, _ = crawl(
        {
            "https://a.example/robots.txt": answer,
            "https://a.example/": links("/one"),
            "https://a.example/one": links(),
        }
    )
    assert paths(report) == ["/"]
    assert not report.robots_reachable


def test_failed_pages_are_listed_and_the_crawl_goes_on() -> None:
    report, _ = crawl(
        {
            "https://a.example/": links("/slow", "/missing", "/same", "/away", "/good"),
            "https://a.example/slow": FetchError("timeout"),
            "https://a.example/same": links("/slow", "/missing", "/same", "/away", "/good"),
            "https://a.example/away": "->https://b.example/",
            "https://b.example/": links(),
            "https://a.example/good": links(text="good"),
        }
    )
    assert paths(report) == ["/", "/good"]
    assert report.skipped == {
        "https://a.example/slow": "timeout",
        "https://a.example/missing": "http_404",
        "https://a.example/same": "duplicate",
        "https://a.example/away": "not_allowed",
    }
    assert report.gone == ["https://a.example/missing"]


def test_the_home_page_may_move() -> None:
    report, _ = crawl(
        {
            "https://a.example/": FetchError("tls"),
            "https://www.a.example/": FetchError("dns"),
            "http://a.example/": "->https://www.new.example/",
            "https://www.new.example/": links("/one"),
            "https://www.new.example/one": links(text="one"),
        }
    )
    assert report.site == "www.new.example"
    assert paths(report) == ["/", "/one"]


@pytest.mark.parametrize(
    ("pages", "error"),
    [
        ({f"{u}a.example/": FetchError("dns") for u in ("https://", "https://www.", "http://")},
         "unreachable"),
        ({"https://a.example/": 500}, "http_error"),
    ],
)  # fmt: skip
def test_an_unreadable_site_gives_a_reason_and_no_pages(pages: Any, error: str) -> None:
    report, _ = crawl(pages)
    assert (report.error, report.pages) == (error, [])


def test_tells_how_far_it_is() -> None:
    pages = {"https://a.example/": links(*(f"/p{n}" for n in range(9)))}
    pages |= {f"https://a.example/p{n}": links(text=f"page {n}") for n in range(9)}
    told: list[tuple[int, int, str]] = []
    Crawl(
        FakeFetcher(pages), max_pages=5, sleep=lambda _: None, on_page=lambda *now: told.append(now)
    ).run("a.example")
    assert [read for read, _, _ in told] == [1, 2, 3, 4, 5]
    assert {known for _, known, _ in told} == {5}
    assert told[0][2] == "https://a.example/"


@pytest.mark.parametrize(("wanted", "most"), [("", 4), ("Crawl-delay: 2", 1)])
def test_reads_a_few_pages_at_once_unless_the_site_asks_for_time(wanted: str, most: int) -> None:
    pages = {
        "https://a.example/robots.txt": f"User-agent: *\n{wanted}\nAllow: /",
        "https://a.example/": links(*(f"/p{n}" for n in range(8))),
    }
    pages |= {f"https://a.example/p{n}": links(text=f"page {n}") for n in range(8)}
    lock, now, seen = threading.Lock(), 0, 0

    class Slow(FakeFetcher):
        def get(self, url: str, **options: Any) -> Page:
            nonlocal now, seen
            if url.endswith("/robots.txt"):  # Read inside the request for the home page.
                return super().get(url, **options)
            with lock:
                now += 1
                seen = max(seen, now)
            time.sleep(0.05)
            try:
                return super().get(url, **options)
            finally:
                with lock:
                    now -= 1

    waits: list[float] = []
    report = Crawl(Slow(pages), max_pages=9, sleep=waits.append).run("a.example")
    assert len(report.pages) == 9
    assert seen == most
    assert len(waits) == 9  # Before llms.txt and each page: requests never start together.


def test_a_slow_site_stops_in_time() -> None:
    ticks = iter(range(0, 100_000, 100))
    pages = {"https://a.example/": links("/a", "/b", "/c", "/d")}
    pages |= {f"https://a.example/{name}": links(text=name) for name in "abcd"}
    crawler = Crawl(
        FakeFetcher(pages), max_pages=10, sleep=lambda _: None, clock=lambda: next(ticks)
    )
    report = crawler.run("a.example")
    assert report.stopped_early
    assert 1 <= len(report.pages) < 5


@pytest.mark.parametrize(
    ("raw", "domain"),
    [
        ("Example.com", "example.com"),
        (" https://www.example.com/about?x=1 ", "example.com"),
        ("http://shop.example.com.pk", "shop.example.com.pk"),
    ],
)
def test_domain_of_a_typed_address(raw: str, domain: str) -> None:
    assert site_domain(raw) == domain


@pytest.mark.parametrize("raw", ["", "shop", "http://localhost", "192.168.1.1", "ftp://a.example"])
def test_a_typed_address_must_be_public(raw: str) -> None:
    with pytest.raises(FetchError):
        site_domain(raw)
