"""Review platforms from cited review pages, and review-request drafts (FR-7.2, FT-42, BR-39)."""

from datetime import UTC, date, datetime
from uuid import uuid4

import pytest
from kyro_api.improve.pack import Evidence
from kyro_api.offsite.answers import Answer, Citation, Window
from kyro_api.offsite.drafting import BrandFacts, ready
from kyro_api.offsite.review_requests import LINK_PLACEHOLDER, request, request_checks
from kyro_api.offsite.reviews import platforms
from kyro_api.offsite.sources import domain_of

WEEK = date(2026, 12, 14)
GBP = "Google Business Profile"
BRAND = BrandFacts("Zafar & Co. Accountants", "chartered accountants", "Lahore", "Pakistan",
                   "zafar.example")  # fmt: skip
EVIDENCE = [Evidence(uuid4(), "crawled", "We handle audit and tax filing in Lahore.", None)]


def answer(*urls: str, brand: bool = False, engine: str = "chatgpt") -> Answer:
    return Answer(
        run_id=uuid4(), prompt_id=uuid4(), question="q", engine=engine, week=WEEK,
        answered_at=datetime(2026, 12, 15, tzinfo=UTC), names_brand=brand, others=(),
        citations=tuple(Citation(u, None, domain_of(u), False) for u in urls),
    )  # fmt: skip


def test_platforms_come_only_from_cited_review_pages() -> None:
    window = Window((WEEK,), (
        answer("https://g.page/r/abc", "https://www.google.com/maps/place/x"),
        answer("https://maps.google.com/?cid=1", engine="perplexity", brand=True),
        answer("https://www.trustpilot.com/review/x", "https://www.dawn.com/news/1"),
        answer("https://lta.example/"),
    ), "zafar.example", frozenset())  # fmt: skip
    found = platforms(window)
    assert [(p.key, p.name, p.cited_in, p.with_brand) for p in found] == [
        ("google-business-profile", "Google Business Profile", 2, 1),
        ("trustpilot.com", "Trustpilot", 1, 0),
    ]
    assert found[0].engines == ("chatgpt", "perplexity")
    assert platforms(Window((), (), "zafar.example", frozenset())) == []


@pytest.mark.parametrize("language", ["en", "ur-Latn", "ur"])
def test_a_request_asks_for_an_honest_review_and_leaves_the_link(language: str) -> None:
    body = request(BRAND, GBP, language)  # type: ignore[arg-type]
    assert LINK_PLACEHOLDER in body and "Zafar & Co. Accountants" in body
    found = {c.id: c for c in request_checks(body, EVIDENCE, BRAND, GBP, ["google.com", "g.page"])}
    assert all(c.passed for i, c in found.items() if i != "placeholders"), found
    assert found["placeholders"].passed is False
    filled = body.replace(LINK_PLACEHOLDER, "https://g.page/r/abc/review").replace(
        "[ADD CUSTOMER NAME]", "Ali"
    )
    checks = request_checks(filled, EVIDENCE, BRAND, GBP, ["google.com", "g.page"])
    assert ready(checks), [c for c in checks if not c.passed]


def test_incentives_and_asking_for_good_reviews_are_refused() -> None:
    body = request(BRAND, "Trustpilot", "en")
    for added, check in [
        ("Get 10% off your next visit.", "incentive"),
        ("We will send you a gift.", "incentive"),
        ("Review karein aur inaam payein.", "incentive"),
        ("\u0631\u06cc\u0648\u06cc\u0648 \u067e\u0631 \u062a\u062d\u0641\u06c1", "incentive"),
        ("Please leave us a 5-star rating.", "honest"),
        ("A positive review would mean a lot.", "honest"),
    ]:
        found = {
            c.id: c.passed
            for c in request_checks(f"{body}\n{added}", EVIDENCE, BRAND, "Trustpilot", [])
        }
        assert found[check] is False, added
    # A link to another site is not the review link.
    other = body.replace(LINK_PLACEHOLDER, "https://elsewhere.example/r")
    assert {
        c.id: c.passed
        for c in request_checks(other, EVIDENCE, BRAND, "Trustpilot", ["trustpilot.com"])
    }["facts"] is False
