"""Saving and reading a crawl, in a real database."""

from collections.abc import Sequence
from typing import Any
from uuid import UUID

import psycopg
from kyro_api.crawler.crawl import CrawledPage, Report
from kyro_api.crawler.embed import DIMENSIONS, Vector, normalize
from kyro_api.crawler.extract import extract
from kyro_api.crawler.readiness import Profile, assess
from kyro_api.crawler.store import load_site, save_crawl, save_readiness
from seed import create_user, insert

Connection = psycopg.Connection[Any]

HOME = """<title>Shop</title><h1>Shop</h1><p>We sell shoes.</p><h2>Open?</h2><p>Every day.</p>
<script type="application/ld+json">{"@type": "Store", "name": "a\\u0000b\\ud800", "x": 1e999}
</script><meta property="article:modified_time" content="2026-05-01T10:00:00+05:00">"""


class CountingEmbedder:
    def __init__(self) -> None:
        self.texts: list[str] = []

    def __call__(self, texts: Sequence[str]) -> list[Vector]:
        self.texts += texts
        return [normalize([float(len(text))] + [1.0] * (DIMENSIONS - 1)) for text in texts]


def new_crawl(connection: Connection, brand: UUID) -> UUID:
    return insert(
        connection, "crawls", brand_id=brand, trigger="setup", page_limit=10, status="succeeded"
    )


def report(**pages: str) -> Report:
    return Report(
        site="www.shop.example",
        pages=[
            CrawledPage(extract(f"https://shop.example/{path}", html.encode()), 200, depth)
            for depth, (path, html) in enumerate(pages.items())
        ],
        skipped={"https://shop.example/slow": "timeout"},
        excluded=["/private"],
        blocked_bots=["PerplexityBot"],
    )


def test_a_second_crawl_updates_in_place(connection: Connection) -> None:
    brand = insert(connection, "brands", user_id=create_user(connection), domain="shop.example")
    embed = CountingEmbedder()
    first = new_crawl(connection, brand)
    save_crawl(connection, brand, first, report(home=HOME, old="<p>Old page</p>"), embed)
    save_crawl(connection, brand, first, report(home=HOME, old="<p>Old page</p>"), embed)
    assert len(embed.texts) == 3  # The same text is not read twice.
    ids = connection.execute("select stable_id, id from passages where brand_id = %s", (brand,))
    before = dict(ids.fetchall())
    assert len(before) == 3

    second = new_crawl(connection, brand)
    changed = report(home=HOME.replace("<h2>Open?</h2><p>Every day.</p>", "<p>And hats.</p>"))
    changed.gone = ["https://shop.example/old"]
    save_crawl(connection, brand, second, changed, embed)
    rows = connection.execute(
        "select stable_id, id, removed_at is null from passages where brand_id = %s", (brand,)
    ).fetchall()
    assert {stable: key for stable, key, _ in rows} == before
    assert sum(live for *_, live in rows) == 2  # The page that is gone keeps its passage.
    pages = connection.execute(
        "select url, gone_at is not null, modified_at::text from pages where brand_id = %s "
        "order by url", (brand,)
    ).fetchall()  # fmt: skip
    assert [(url, gone) for url, gone, _ in pages] == [
        ("https://shop.example/home", False),
        ("https://shop.example/old", True),
    ]
    assert pages[0][2].startswith("2026-05-01")


def test_the_report_and_readiness_are_stored(connection: Connection) -> None:
    brand = insert(connection, "brands", user_id=create_user(connection), domain="shop.example")
    crawl = new_crawl(connection, brand)
    embed = CountingEmbedder()
    saved = report(home=HOME)
    save_crawl(connection, brand, crawl, saved, embed)
    row = connection.execute(
        "select site_host, skipped, excluded_paths, blocked_bots, robots_reachable from crawls "
        "where id = %s", (crawl,)
    ).fetchone()  # fmt: skip
    assert row == ("www.shop.example", saved.skipped, ["/private"], ["PerplexityBot"], True)

    site = load_site(connection, brand, crawl)
    original = saved.pages[0].content
    assert site.pages[0].passages == original.passages
    assert site.pages[0].questions == original.questions
    assert site.pages[0].word_count == original.word_count
    assert site.blocked_bots == ["PerplexityBot"]
    assert len(site.vectors) == len(original.passages)

    result = assess(site, Profile("Shop", "shoes"), ["where to buy shoes"], embed)
    save_readiness(connection, brand, crawl, result)
    save_readiness(connection, brand, crawl, result)
    stored = connection.execute(
        "select score, band, jsonb_array_length(checks) from readiness_reports "
        "where brand_id = %s", (brand,)
    ).fetchall()  # fmt: skip
    assert [(float(s), b, n) for s, b, n in stored] == [(result.score, result.band, 17)]


def test_saving_tells_how_far_it_is(connection: Connection) -> None:
    brand = insert(connection, "brands", user_id=create_user(connection), domain="shop.example")
    told: list[tuple[str, int, int]] = []
    save_crawl(
        connection, brand, new_crawl(connection, brand), report(home=HOME, old="<p>Old page</p>"),
        CountingEmbedder(), tell=lambda stage, done, total, _: told.append((stage, done, total)),
    )  # fmt: skip
    assert told == [("understanding", 0, 3), ("saving", 0, 3)]
