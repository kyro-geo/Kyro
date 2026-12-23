"""Off-Site drafts and their live checks (FR-7.1, FR-7.4, BR-25, FT-71, D-090)."""

from uuid import uuid4

from kyro_api.improve.pack import Evidence
from kyro_api.offsite.drafting import (
    BrandFacts,
    listing,
    listing_checks,
    outreach,
    pick_facts,
    ready,
)

BRAND = BrandFacts("Zafar & Co. Accountants", "chartered accountants", "Lahore", "Pakistan",
                   "zafar.example")  # fmt: skip
EVIDENCE = [
    Evidence(uuid4(), "crawled", "We handle statutory audit and tax filing for private limited "
             "companies in Lahore. Our office is open six days a week.", None),
    Evidence(uuid4(), "user", "A business tax return costs Rs 8,000 for the first year.", None),
    Evidence(uuid4(), "crawled", "Read our privacy policy.", None),
]  # fmt: skip


def checks(body: str) -> dict[str, bool]:
    return {c.id: c.passed for c in listing_checks(body, EVIDENCE, BRAND)}


def test_facts_are_picked_by_shared_words() -> None:
    picked = pick_facts(EVIDENCE, ["tax filing for companies in Lahore"])
    assert picked[0].startswith("We handle statutory audit")
    assert pick_facts(EVIDENCE, ["dentist"]) == []


def test_the_first_draft_passes_every_check_but_its_placeholders() -> None:
    body = listing(BRAND, pick_facts(EVIDENCE, ["tax return cost", "audit firm Lahore"]))
    assert "Rs 8,000" in body and "[ADD PHONE]" in body
    assert checks(body) == {"facts": True, "claims": True, "placeholders": False}
    filled = body.replace("[ADD ADDRESS]", "Gulberg").replace("[ADD PHONE]", "0300 1234567")
    # A phone number that is not on the site is a contact detail the evidence does not hold.
    assert checks(filled)["facts"] is False
    filled = body.replace("[ADD ADDRESS]", "Gulberg III").replace("Phone: [ADD PHONE]", "")
    result = checks(filled)
    assert result["placeholders"] and result["claims"]


def test_hash_one_and_best_fail_the_claims_check() -> None:
    """FT-71."""
    for claim in ("We are the #1 firm.", "No. 1 in Lahore", "The best accountants",
                  "Award-winning service", "Results guaranteed", "Rated top in town",
                  "The most trusted firm", "Premier service", "No1 firm", "Number 1",
                  "The b\u0435st firm", "The b\u00e9st firm"):  # fmt: skip
        assert checks(f"Business name: Zafar & Co. Accountants\n{claim}")["claims"] is False
    assert checks("Business name: Zafar & Co. Accountants\nRoom 12 in block 1")["claims"]


def test_an_invented_number_or_quotation_fails_the_fact_check() -> None:
    body = listing(BRAND, [])
    assert checks(body.replace("[ADD SHORT DESCRIPTION]", "Serving 500 clients."))["facts"] is False
    assert checks(body.replace("[ADD SHORT DESCRIPTION]", "A business tax return costs Rs 8,000 "
                               "for the first year."))["facts"]  # fmt: skip
    # The same price with other words beside it is not the evidence's claim (D-088).
    reframed = body.replace("[ADD SHORT DESCRIPTION]", "A return costs Rs 8,000 a month.")
    assert checks(reframed)["facts"] is False
    quoted = body.replace("[ADD SHORT DESCRIPTION]", "Clients say \u201cthe finest in town\u201d.")
    assert checks(quoted)["facts"] is False


def test_outreach_is_a_short_note_with_a_contact_placeholder() -> None:
    body = outreach(BRAND, pick_facts(EVIDENCE, ["tax filing"]), "FBR filing guide")
    assert body.startswith("Hello, I am writing from Zafar & Co. Accountants in Lahore.")
    assert "[ADD CONTACT NAME AND EMAIL]" in body
    # Unknown names fail; the target question's words are allowed.
    assert not listing_checks(body, EVIDENCE, BRAND)[0].passed
    found = listing_checks(body, EVIDENCE, BRAND, ["FBR filing guide"])
    assert [c.id for c in found if not c.passed] == ["placeholders"]
    assert not ready(found)


def test_possessives_and_long_text_are_not_unknown_facts() -> None:
    assert checks("Business name: Zafar & Co. Accountants\nLahore's tax filing")["facts"]
    long = "We handle statutory audit and tax filing for private limited companies in Lahore. "
    assert checks("Description: " + long * 20)["facts"]


def test_names_of_others_are_taken_out_of_questions() -> None:
    from kyro_api.offsite.drafting import without_names

    assert without_names("Is Lahore Tax Advisors good for audits?", ["Lahore Tax Advisors"]) == (
        "Is good for audits?"
    )
