"""New competitor pages: the daily sitemap diff, one alert email per brand and day, the section's
API and the alert's own unsubscribe link (FR-3.5, BR-9, FT-16, D-096).

Sites are held in memory: no request leaves the test.
"""

from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import patch
from uuid import UUID, uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from kyro_api import mail, new_pages
from kyro_api.crawler.sitemaps import Sitemap
from kyro_api.notifications import unsubscribe_token
from kyro_api.settings import Settings
from pydantic import SecretStr
from seed import insert
from test_agency import agency
from test_crawl import FakeFetcher

Connection = psycopg.Connection[Any]
KEY = "test-email-token-key"
DAY = datetime(2026, 12, 21, 6, tzinfo=UTC)


@pytest.fixture(autouse=True)
def signing_key(settings: Settings) -> None:
    settings.email_token_key = SecretStr(KEY)


def urlset(*paths: str, domain: str) -> str:
    body = "".join(f"<url><loc>https://{domain}{p}</loc></url>" for p in paths)
    return f'<?xml version="1.0"?><urlset xmlns="x">{body}</urlset>'


class Site(FakeFetcher):
    """One competitor site whose sitemap the test changes."""

    def __init__(self, domain: str, *paths: str) -> None:
        super().__init__({f"https://{domain}/robots.txt": "User-agent: *\n"})
        self.domain = domain
        self.publish(*paths)

    def publish(self, *paths: str) -> None:
        self.pages[f"https://{self.domain}/sitemap.xml"] = urlset(*paths, domain=self.domain)


def setup(db: Connection, plan: str = "pro") -> tuple[UUID, UUID, UUID, str, dict[str, str]]:
    user, headers = agency(db, plan)
    brand = insert(db, "brands", user_id=user, domain=f"own-{uuid4().hex[:8]}.example",
                   name="Own Firm", country="PK", status="active")  # fmt: skip
    domain = f"rival-{uuid4().hex[:8]}.example"
    competitor = insert(db, "competitors", brand_id=brand, domain=domain, name="Rival")
    return user, brand, competitor, domain, headers


def emails(db: Connection, user: UUID) -> list[str]:
    rows = db.execute(
        "select ref from email_log where user_id = %s and kind = 'new_competitor_pages'", (user,)
    ).fetchall()
    return [r for (r,) in rows]


def test_the_first_check_is_a_baseline_and_a_new_page_sends_one_email(db: Connection) -> None:
    user, brand, _, domain, _ = setup(db)
    site = Site(domain, "/", "/tax", "/about")

    assert new_pages.check_brand(db, site, brand, now=DAY) == 0  # Baseline: nothing is "new".
    assert emails(db, user) == []
    site.publish("/", "/tax", "/about", "/payroll")
    # Within the day nothing is read again.
    assert new_pages.check_brand(db, site, brand, now=DAY + timedelta(hours=10)) == 0
    later = DAY + timedelta(days=1)
    assert new_pages.check_brand(db, site, brand, now=later) == 1
    assert emails(db, user) == [new_pages.ref(brand, later)]
    # A replayed job finds nothing new and queues nothing more.
    assert new_pages.check_brand(db, site, brand, now=later + timedelta(hours=21)) == 0
    assert len(emails(db, user)) == 1
    check = db.execute(
        "select status, urls, new_urls from sitemap_checks where brand_id = %s", (brand,)
    ).fetchone()
    assert check == ("succeeded", 4, 0)


def test_a_missing_sitemap_is_skipped_with_its_reason(db: Connection) -> None:
    _, brand, _, domain, _ = setup(db)
    site = Site(domain)
    del site.pages[f"https://{domain}/sitemap.xml"]

    assert new_pages.check_brand(db, site, brand, now=DAY) == 0
    check = db.execute(
        "select status, error_code from sitemap_checks where brand_id = %s", (brand,)
    ).fetchone()
    assert check == ("skipped", "no_sitemap")


def test_an_empty_or_cut_sitemap_is_recorded_and_announces_nothing(db: Connection) -> None:
    user, brand, competitor, domain, _ = setup(db)
    site = Site(domain)  # A valid sitemap with no page on the site.
    assert new_pages.check_brand(db, site, brand, now=DAY) == 0
    check = db.execute(
        "select status, urls from sitemap_checks where competitor_id = %s", (competitor,)
    ).fetchone()
    assert check == ("succeeded", 0)

    # A list cut by the caps records its pages quietly: a fuller read later finds no "new" ones.
    site.publish("/a", "/b")
    later = DAY + timedelta(days=1)
    with patch.object(new_pages, "read", return_value=Sitemap([f"https://{domain}/a"], True)):
        assert new_pages.check_brand(db, site, brand, now=later) == 0
    assert new_pages.check_brand(db, site, brand, now=later + timedelta(days=1)) == 1
    assert len(emails(db, user)) == 1


def test_the_email_is_queued_with_its_pages_before_a_later_competitor_fails(
    db: Connection,
) -> None:
    user, brand, _, domain, _ = setup(db)
    other = f"second-{uuid4().hex[:8]}.example"
    insert(db, "competitors", brand_id=brand, domain=other, name="Second")
    site = Site(domain, "/")
    site.pages[f"https://{other}/robots.txt"] = "User-agent: *\n"
    site.pages[f"https://{other}/sitemap.xml"] = urlset("/", domain=other)
    new_pages.check_brand(db, site, brand, now=DAY)
    site.publish("/", "/new")
    real = new_pages.read

    def crash_on_second(fetcher: Any, name: str) -> Sitemap:
        if name == other:
            raise KeyboardInterrupt  # The worker dies here, after the first competitor.
        return real(fetcher, name)

    later = DAY + timedelta(days=1)
    with (
        patch.object(new_pages, "read", side_effect=crash_on_second),
        pytest.raises(KeyboardInterrupt),
    ):
        new_pages.check_brand(db, site, brand, now=later)
    assert emails(db, user) == [new_pages.ref(brand, later)]


def test_plans_without_the_feature_are_never_checked(db: Connection) -> None:
    _, brand, _, domain, _ = setup(db, "starter")
    site = Site(domain, "/")
    assert brand not in new_pages.due_brands(db, DAY)
    assert new_pages.check_brand(db, site, brand, now=DAY) == 0
    assert site.requests == []
    _, pro_brand, _, _, _ = setup(db, "pro")
    assert pro_brand in new_pages.due_brands(db, DAY)


def test_the_alert_switch_stops_the_email(db: Connection) -> None:
    user, brand, _, domain, _ = setup(db)
    db.execute(
        "insert into notification_preferences (user_id, alert_new_competitor_page) "
        "values (%s, false)",
        (user,),
    )
    site = Site(domain, "/")
    new_pages.check_brand(db, site, brand, now=DAY)
    site.publish("/", "/new")
    assert new_pages.check_brand(db, site, brand, now=DAY + timedelta(days=1)) == 1
    assert emails(db, user) == []


def test_the_email_lists_the_pages_and_has_its_own_unsubscribe(
    api: TestClient, db: Connection, settings: Settings
) -> None:
    user, brand, _, domain, _ = setup(db)
    site = Site(domain, "/")
    new_pages.check_brand(db, site, brand, now=DAY)
    site.publish("/", "/new-service", "/blog/tax-2027")
    later = DAY + timedelta(days=1)
    new_pages.check_brand(db, site, brand, now=later)
    row = {"user_id": user, "kind": "new_competitor_pages",
           "ref": new_pages.ref(brand, later), "created_at": later}  # fmt: skip

    message = mail.compose(db, row, settings)
    assert message is not None
    assert message.subject == "New competitor pages for Own Firm"
    assert f"- Rival: https://{domain}/new-service" in message.text
    assert "not proof" in message.text
    token = unsubscribe_token(KEY, user, "alert_new_competitor_page")
    assert token in message.text
    assert dict(message.headers)["List-Unsubscribe-Post"] == "List-Unsubscribe=One-Click"

    done = api.post("/api/email/unsubscribe", json={"token": token})
    assert done.json() == {"scope": "alert_new_competitor_page"}
    switches = db.execute(
        "select weekly_email, alert_new_competitor_page from notification_preferences "
        "where user_id = %s",
        (user,),
    ).fetchone()
    assert switches == (True, False)
    assert mail.compose(db, row, settings) is None  # Turned off since it was queued.


def test_the_section_lists_new_pages_for_pro_only(api: TestClient, db: Connection) -> None:
    _, brand, _, domain, headers = setup(db)
    site = Site(domain, "/")
    now = datetime.now(UTC)
    new_pages.check_brand(db, site, brand, now=now - timedelta(days=2))
    site.publish("/", "/fresh")
    new_pages.check_brand(db, site, brand, now=now - timedelta(hours=1))

    body = api.get(f"/api/brands/{brand}/new-competitor-pages", headers=headers).json()
    assert [(p["url"], p["competitor"]) for p in body["pages"]] == [
        (f"https://{domain}/fresh", "Rival")
    ]
    assert body["sitemaps"][0]["status"] == "succeeded"
    assert body["data_as_of"] is not None

    _, starter_brand, _, _, starter = setup(db, "starter")
    refused = api.get(f"/api/brands/{starter_brand}/new-competitor-pages", headers=starter)
    assert refused.status_code == 402
    assert refused.json()["detail"]["required_plan"] == "pro"
    _, _, _, _, other = setup(db)
    assert api.get(f"/api/brands/{brand}/new-competitor-pages", headers=other).status_code == 404


def test_cover_this_topic_makes_one_task_with_its_reason(api: TestClient, db: Connection) -> None:
    _, brand, _, domain, headers = setup(db)
    site = Site(domain, "/", "/old-page")
    now = datetime.now(UTC)
    new_pages.check_brand(db, site, brand, now=now - timedelta(days=2))
    site.publish("/", "/old-page", "/services/payroll-for-schools.html", "/p/123")
    new_pages.check_brand(db, site, brand, now=now - timedelta(hours=1))
    path = f"/api/brands/{brand}/new-competitor-pages"
    topics = {p["url"]: p["topic"] for p in api.get(path, headers=headers).json()["pages"]}
    url = f"https://{domain}/services/payroll-for-schools.html"
    assert topics == {url: "Payroll for schools", f"https://{domain}/p/123": None}

    def cover(address: str, who: dict[str, str] = headers) -> Any:
        return api.post(f"{path}/cover", json={"url": address}, headers=who)

    made = cover(url)
    assert made.status_code == 200, made.text
    assert made.json()["target"].startswith("/blog-writer?topic=Payroll%20for%20schools&task=")
    assert cover(url).json() == made.json()
    [topic] = api.get(f"/api/brands/{brand}/blog/topics", headers=headers).json()["topics"]
    assert (topic["topic"], topic["status"], topic["competitors"]) == (
        "Payroll for schools", "in_progress", ["Rival"],
    )  # fmt: skip
    assert url in topic["why"][0]
    # Only a page of the section: not the baseline, not any address.
    assert cover(f"https://{domain}/old-page").status_code == 404
    assert cover("https://elsewhere.example/x").status_code == 404
    assert cover(f"https://{domain}/p/123").status_code == 409
    _, _, _, _, other = setup(db)
    assert cover(url, other).status_code == 404
    db.execute("update competitors set status = 'removed' where brand_id = %s", (brand,))
    assert cover(url).status_code == 404


@pytest.mark.parametrize(("url", "topic"), [
    ("https://a.example/", None),
    ("https://a.example/2026/12/", None),
    ("https://a.example/blog/tax_filing-guide/", "Tax filing guide"),
    ("https://a.example/%D9%B9%DB%8C%DA%A9%D8%B3-%D9%81%DB%8C%D8%B3", "ٹیکس فیس"),
])  # fmt: skip
def test_a_topic_is_read_from_the_address(url: str, topic: str | None) -> None:
    assert new_pages.topic_of(url) == topic


def test_customers_cannot_write_the_diff(db: Connection) -> None:
    grants = db.execute(
        "select privilege_type from information_schema.role_table_grants "
        "where grantee = 'kyro_user' and table_name in ('competitor_pages_seen', 'sitemap_checks')"
    ).fetchall()
    assert {g for (g,) in grants} == {"SELECT"}
