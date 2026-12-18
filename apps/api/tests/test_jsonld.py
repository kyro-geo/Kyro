"""JSON-LD built from templates, and the schema.org type check (FR-4.5, FT-38, D-063)."""

import json
from datetime import UTC, datetime

import pytest
from kyro_api.improve.factguard import QUOTE, STAT
from kyro_api.improve.jsonld import TYPES, Brand, Faq, Page, build, check

BRAND = Brand(name="Zafar & Co.", domain="zafarco.pk", city="Lahore", country="PK")
PAGE = Page(
    url="https://zafarco.pk/tax",
    title="Tax returns in Lahore",
    text="Salaried returns cost Rs 5,000. Call 0300 1234567 or email info@zafarco.pk.",
    published_at=datetime(2026, 3, 1, tzinfo=UTC),
    modified_at=None,
)
SOURCES = [PAGE.text, "We have filed returns since 2015."]


def made(kind: str, faqs: tuple[Faq, ...] = ()):  # type: ignore[no-untyped-def]
    return build(kind, brand=BRAND, page=PAGE, sources=SOURCES, faqs=faqs)  # type: ignore[arg-type]


@pytest.mark.parametrize("kind", TYPES)
def test_every_type_passes_the_type_check(kind: str) -> None:  # FT-38
    built = made(kind, (Faq("How much is a salaried return?", "It costs Rs 5,000."),))
    assert built.checked.valid, built.checked.problems
    assert json.loads(built.json)["@type"] == kind


def test_organization_uses_only_stored_facts() -> None:
    block = made("Organization").block
    assert block["name"] == "Zafar & Co." and block["url"] == "https://zafarco.pk"
    assert block["telephone"] == "0300 1234567" and block["email"] == "info@zafarco.pk"
    assert block["address"] == {
        "@type": "PostalAddress", "addressLocality": "Lahore", "addressCountry": "PK"
    }  # fmt: skip
    nameless = build("Organization", brand=Brand(None, "x.pk", None, None), page=PAGE, sources=[])
    assert nameless.block["name"] == "[ADD BUSINESS NAME]"
    assert not nameless.complete and nameless.checked.valid
    assert "telephone" not in nameless.block  # Nothing invented.


def test_faq_answers_go_through_the_fact_guard() -> None:
    built = made(
        "FAQPage",
        (
            Faq("How much is a salaried return?", "It costs Rs 5,000."),
            Faq("Are clients happy?", 'One client said "best firm in Lahore".'),
            Faq("How many clients?", "We have 900 clients."),
        ),
    )
    answers = [q["acceptedAnswer"]["text"] for q in built.block["mainEntity"]]
    assert answers[0] == "It costs Rs 5,000."
    assert QUOTE in answers[1] and "best firm" not in answers[1]
    assert STAT in answers[2] and "900" not in answers[2]
    assert not built.complete and len(built.notes) == 2


def test_article_and_product_leave_placeholders_not_guesses() -> None:
    article = made("Article").block
    assert article["datePublished"] == "2026-03-01"
    assert article["author"]["name"] == "[ADD AUTHOR]"
    product = made("Product").block
    assert product["offers"]["price"] == "5000" and product["offers"]["priceCurrency"] == "PKR"
    bare = build("Product", brand=BRAND, page=Page("https://x.pk/a", None, "Hi.", None, None),
                 sources=[])  # fmt: skip
    assert bare.block["offers"]["price"] == "[ADD PRICE]" and not bare.complete


def test_a_value_cannot_close_the_script_element() -> None:
    hostile = Brand(name="</script><script>alert(1)</script>", domain="x.pk", city=None,
                    country=None)  # fmt: skip
    built = build("Organization", brand=hostile, page=PAGE, sources=[])
    assert "</script><script>" not in built.script
    assert built.script.count("</script>") == 1
    assert json.loads(built.json)["name"] == hostile.name  # Escaping keeps the value.


@pytest.mark.parametrize(
    ("block", "problem"),
    [
        ("{", "Not valid JSON"),
        ("[]", "one JSON object"),
        ('{"@context": "http://schema.org", "@type": "Organization", "name": "A", '
         '"url": "https://a.pk"}', "@context"),
        ('{"@context": "https://schema.org", "@type": "Thing"}', "@type"),
        ('{"@context": "https://schema.org", "@type": "Organization", "name": "A"}',
         "url is required"),
        ('{"@context": "https://schema.org", "@type": "Organization", "name": "A", '
         '"url": "javascript:alert(1)"}', "http or https"),
        ('{"@context": "https://schema.org", "@type": "Organization", "name": "A", '
         '"url": "https://a.pk", "rating": "5"}', "not a property"),
        ('{"@context": "https://schema.org", "@type": "Article", "headline": "A", '
         '"datePublished": "1 March", "author": {"@type": "Person", "name": "B"}, '
         '"publisher": {"@type": "Organization", "name": "A", "url": "https://a.pk"}}',
         "ISO 8601"),
        ('{"@context": "https://schema.org", "@type": "Product", "name": "A", '
         '"offers": {"@type": "Offer", "price": "Rs 5,000", "priceCurrency": "Rupees"}}',
         "number"),
        ('{"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": '
         '[{"@type": "Question", "name": "Q"}]}', "acceptedAnswer is required"),
    ],
)  # fmt: skip
def test_the_type_check_catches_invalid_blocks(block: str, problem: str) -> None:  # FT-38
    found = check(block)
    assert not found.valid and any(problem in p for p in found.problems), found.problems


def test_an_faq_block_without_questions_is_marked_not_empty() -> None:
    built = made("FAQPage")
    assert built.checked.valid and not built.complete
    assert built.block["mainEntity"][0]["name"] == "[ADD QUESTION]"
