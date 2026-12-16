"""The readiness rubric with a simple stand-in for the embedding model (FT-09)."""

from collections.abc import Sequence

import pytest
from kyro_api.crawler import readiness
from kyro_api.crawler.detect import detect
from kyro_api.crawler.embed import Vector, normalize
from kyro_api.crawler.extract import Content, extract
from kyro_api.crawler.readiness import Profile, Report, Site, assess

VOCABULARY = ["accountants", "tax", "lahore", "fees", "parking"]
PROFILE = Profile(name="Example Books", category="accountants", city="Lahore")
QUESTIONS = ["accountants lahore", "tax fees"]

GOOD = f"""<html><head><title>Example Books | Accountants in Lahore</title>
<script type="application/ld+json">{{"@type": "AccountingService", "name": "Example Books",
"address": {{"addressLocality": "Lahore", "addressCountry": "PK"}},
"sameAs": ["https://www.facebook.com/x", "https://pk.linkedin.com/x", "https://instagram.com/x"]}}
</script></head><body><h1>Accountants in Lahore</h1>
<p>accountants lahore. We keep the books for small companies.</p>
<h2>tax fees?</h2><p>tax fees. {"These words make a short sentence. " * 60}</p>
<ul><li>One</li></ul><a href="/about">About</a></body></html>"""


def embed(texts: Sequence[str]) -> list[Vector]:
    return [
        normalize([float(word in text.lower()) for word in VOCABULARY] + [0.01]) for text in texts
    ]


def site(*pages: Content, **facts: object) -> Site:
    vectors = [v for page in pages for v in embed([passage.text for passage in page.passages])]
    return Site(pages, vectors, **facts)  # type: ignore[arg-type]


def points(report: Report) -> dict[str, float]:
    return {check.id: check.points for check in report.checks}


def test_the_five_parts_add_up_to_100() -> None:
    page = extract("https://books.example/", GOOD.encode())
    report = assess(site(page), PROFILE, QUESTIONS, embed)
    totals: dict[str, float] = {}
    for check in report.checks:
        totals[check.category] = totals.get(check.category, 0) + check.max_points
    assert totals == {"content": 25, "relevance": 25, "entity": 20, "faq": 15, "access": 15}


def test_a_good_page_gets_its_points() -> None:
    page = extract("https://books.example/", GOOD.encode())
    report = assess(site(page), PROFILE, QUESTIONS, embed)
    assert points(report) == {
        "word_count": 5, "readability": 5, "headings": 5, "lists": 5, "direct_answer": 5,
        "relevance": 25, "faq": 7.5,
        "name_on_home": 5, "name_in_data": 3, "category": 4, "city": 4, "about_page": 4,
        "structured_data": 6, "bots": 3, "readable": 3, "profiles": 3, "llms_txt": 0,
    }  # fmt: skip
    assert (report.score, report.band) == (92.5, "excellent")


def test_an_empty_page_gets_no_points_for_its_content() -> None:
    page = extract("https://books.example/", b'<div id="root"></div>')
    report = assess(
        site(page, robots_reachable=False),
        Profile("Example Books", "accountants"),
        QUESTIONS,
        embed,
    )
    assert (report.score, report.band) == (0, "critical")
    assert all(check.detail for check in report.checks)


def test_blocked_robots_cost_points_and_are_named() -> None:
    page = extract("https://books.example/", GOOD.encode())
    report = assess(site(page, blocked_bots=["OAI-SearchBot"]), PROFILE, QUESTIONS, embed)
    (check,) = [check for check in report.checks if check.id == "bots"]
    assert (check.points, check.detail) == (2.25, "robots.txt keeps out OAI-SearchBot.")


def test_llms_txt_is_shown_but_never_scored() -> None:
    page = extract("https://books.example/", GOOD.encode())
    with_file = assess(site(page, has_llms_txt=True), PROFILE, QUESTIONS, embed)
    assert with_file.score == assess(site(page), PROFILE, QUESTIONS, embed).score


def test_readiness_needs_pages_and_questions() -> None:
    page = extract("https://books.example/", GOOD.encode())
    for pages, questions in (([], QUESTIONS), ([page], [])):
        with pytest.raises(ValueError, match="at least one"):
            assess(site(*pages), PROFILE, questions, embed)


def test_names_match_whole_words_in_any_script() -> None:
    assert readiness._contains("Welcome to EXAMPLE-BOOKS!", ["Example Books"])
    assert not readiness._contains("Artisan shop", ["Art"])
    assert readiness._contains("لاہور میں دفتر", ["لاہور"])
    assert readiness._mentions("An accountant you can trust", "accountants")
    assert not readiness._mentions("We sell shoes", "accountants")
    assert not readiness._mentions("anything", "")


def test_sentence_length_counts_every_script() -> None:
    assert readiness.sentence_length("One two three four five. Six seven eight nine ten?") == 5
    assert readiness.sentence_length("ایک دو تین چار\u06d4 پانچ چھ سات آٹھ؟") == 4
    assert readiness.sentence_length("Menu\nHome") is None


def test_detects_the_business_from_its_pages() -> None:
    page = extract("https://books.example/", GOOD.encode())
    found = detect([page], "books.example")
    assert (found.name, found.category) == ("Example Books", "accountants")
    assert (found.city, found.country) == ("Lahore", "PK")


@pytest.mark.parametrize(
    ("html", "domain", "name", "city", "country"),
    [
        ("<title>Home | Example Dental</title><footer>Multan</footer>", "exampledental.pk",
         "Example Dental", "Multan", "PK"),
        ("<title>Welcome</title>", "a.example", None, None, None),
        ("<footer>Lahore, Karachi</footer>", "a.example", None, None, None),
        ('<script type="application/ld+json">{"@type":"Store","name":7,"address":[3]}</script>',
         "a.example", None, None, None),
    ],
)  # fmt: skip
def test_detects_only_what_is_there(
    html: str, domain: str, name: str | None, city: str | None, country: str | None
) -> None:
    found = detect([extract(f"https://{domain}/", html.encode())], domain)
    assert (found.name, found.city, found.country, found.category) == (name, city, country, None)
