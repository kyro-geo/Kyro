"""The fact guard (Algorithm 6, BR-25, D-014, FR-4.2): UT-09, UT-13 to UT-17, FT-62, NF-18."""

import time
from uuid import uuid4

import pytest
from kyro_api.improve.factguard import (
    QUOTE,
    STAT,
    Edit,
    Source,
    claims,
    entities,
    protected,
    strongest,
    validate,
)

PAGE = Source(
    "Zafar & Co. files income tax returns for salaried people in Lahore. "
    "Fees start at Rs 5,000 per return. We have served 1,200 clients since 2009. "
    "Call 0300-1234567 or write to hello@zafar.example. Returns are filed within 3 days."
)
FACT = Source("Our team has 4 chartered accountants.", uuid4())
SOURCES = [PAGE, FACT]


def check(original: str, proposed: str, **kwargs):  # type: ignore[no-untyped-def]
    return validate(Edit(original, proposed, kwargs.pop("refs", ())), SOURCES, **kwargs)


def test_reads_numbers_of_every_kind() -> None:
    found = {(c.kind, c.value, c.currency, c.unit) for c in claims(
        "Rs 5,000 a return, 40% faster, since 2009, three weeks, 2.5 lakh rupees, $19"
    )}  # fmt: skip
    assert ("currency", 5000, "pkr", None) in {(k, v, c, None) for k, v, c, _ in found}
    assert ("percent", 40, None, "faster") in found
    assert ("year", 2009, None, None) in found
    assert ("count", 3, None, "week") in found
    assert ("currency", 250000, "pkr", None) in {(k, v, c, None) for k, v, c, _ in found}
    assert ("currency", 19, "usd", None) in found


def test_urdu_digits_compare_with_latin_ones() -> None:
    assert claims("۱۲۰۰ clients")[0].value == 1200


def test_one_of_the_best_is_not_a_number() -> None:
    assert claims("one of the best firms") == []


def test_a_supported_number_passes() -> None:
    result = check("We file returns.", "We have served 1,200 clients since 2009 and file returns.")
    assert result.verdict == "accepted", result.reasons
    assert STAT not in result.text


def test_an_invented_statistic_becomes_a_placeholder() -> None:  # UT-09, UT-13, BR-T09
    result = check("We file returns.", "We file returns, and 98% of clients get a refund.")
    assert result.verdict == "placeholder"
    assert "98" not in result.text and STAT in result.text
    assert result.key_points.blocked == 1


def test_a_known_value_on_another_claim_is_not_support() -> None:  # D-014
    result = check("We file returns.", "We file returns for 1,200 companies every month.")
    assert result.verdict == "placeholder"


def test_evidence_numbers_count_as_sources() -> None:
    result = check("Our team is small.", "Our team has 4 chartered accountants.")
    assert result.verdict == "accepted", result.reasons


def test_an_invented_quotation_is_replaced() -> None:  # FR-4.8
    result = check("We file returns.", 'We file returns. "Best accountant in Pakistan," says Dawn.')
    assert QUOTE in result.text and "Best accountant" not in result.text
    assert result.verdict == "flagged"  # Dawn is a name no source has.


def test_a_quotation_from_the_page_stays() -> None:
    result = check("We file returns.", 'As we say, "Fees start at Rs 5,000 per return."')
    assert QUOTE not in result.text
    assert result.verdict == "accepted", result.reasons


def test_an_unknown_name_flags_the_edit() -> None:  # UT-14
    result = check("We file returns.", "We file returns, as recommended by the FBR and Deloitte.")
    assert result.verdict == "flagged"
    assert "Deloitte" in (result.reason or "")


def test_the_brand_name_is_always_allowed() -> None:
    result = check("We file returns.", "Zafar Tax Desk files returns.", names=["Zafar Tax Desk"])
    assert result.verdict == "accepted", result.reasons


def test_a_changed_price_is_rejected() -> None:  # UT-15, FT-62
    result = check("Fees start at Rs 5,000 per return.", "Fees start at Rs 4,000 per return.")
    assert result.verdict == "rejected"
    assert "Rs 5,000" in result.key_points.contradicted


def test_a_dropped_key_point_is_rejected() -> None:  # FR-4.2
    result = check(
        "Returns are filed within 3 days. Call 0300-1234567.", "Returns are filed quickly."
    )
    assert result.verdict == "rejected"
    assert result.key_points.dropped


def test_a_contradicted_duration_is_rejected() -> None:
    result = check("Returns are filed within 3 days.", "Returns are filed within 5 days.")
    assert result.verdict == "rejected"
    assert result.key_points.contradicted == ["3 days"]


def test_an_added_link_is_rejected() -> None:  # UT-15
    result = check("Write to us.", "Write to us at https://evil.example/claim.")
    assert result.verdict == "rejected"


def test_a_contact_from_the_page_may_be_added() -> None:
    result = check("Write to us.", "Write to us at hello@zafar.example.")
    assert result.verdict == "accepted", result.reasons


def test_an_unknown_evidence_reference_is_rejected() -> None:  # SEC-9
    result = check("We file returns.", "We file returns.", refs=[uuid4()])
    assert result.verdict == "rejected"
    known = check("We file returns.", "We file returns.", refs=[FACT.evidence_id])
    assert known.verdict == "accepted"


def test_an_empty_edit_is_rejected() -> None:
    assert check("We file returns.", "  ").verdict == "rejected"


def test_a_flipped_negation_flags_the_edit() -> None:  # UT-17
    result = check("We do not charge extra for late filing.", "We charge extra for late filing.")
    assert result.verdict == "flagged"
    same = check(
        "We don't charge extra for late filing.", "We do not charge extra for late filing."
    )
    assert same.verdict == "accepted", same.reasons


def test_a_weak_meaning_match_flags_the_edit() -> None:  # UT-17
    result = check("We file returns.", "We file returns well.", similarity=lambda a, b: 0.3)
    assert result.verdict == "flagged"
    close = check("We file returns.", "We file returns well.", similarity=lambda a, b: 0.9)
    assert close.verdict == "accepted"


def test_a_long_edit_is_flagged() -> None:  # UT-16
    result = check("We file returns.", "We file returns. " + "Clear advice. " * 40)
    assert result.verdict == "flagged"


def test_the_strongest_reason_decides() -> None:
    result = check("Fees start at Rs 5,000 per return.", "Fees start at Rs 4,000, 90% cheaper.")
    assert result.verdict == "rejected"
    assert strongest(["accepted", "placeholder", "flagged"]) == "flagged"
    assert strongest([]) == "accepted"


def test_an_accepted_edit_never_holds_an_unsupported_number() -> None:  # NF-18
    for proposed in ("Over 5,000 happy clients.", "Rated 4.9 by 300 clients.", "Since 1998."):
        result = check("", proposed)
        assert result.verdict != "accepted"
        assert not any(c.value in (5000, 4.9, 300, 1998) for c in claims(result.text))


def test_entities_skip_sentence_starts() -> None:
    assert entities("Returns are due. We help. Ask Ali Raza at FBR.") == ["Ali Raza", "FBR"]


def test_protected_ignores_formatting() -> None:
    assert set(protected("Call 0300 1234567")) == set(protected("Call 0300-1234567"))


# Regression tests from the independent review of D-060 ----------------------------------------

REVIEW = [Source(
    "Zafar Accountants offers tax filing for salaried people in Lahore. Our fee for a return is "
    "Rs 5,000. We have served 1,200 clients since 2015. Returns take 3 weeks. "
    "Call 0300-1234567 or visit https://zafar.pk/tax."
)]  # fmt: skip
BASE = "We file tax returns for salaried people in Lahore."


def guard(original: str, proposed: str):  # type: ignore[no-untyped-def]
    return validate(Edit(original, proposed), REVIEW)


@pytest.mark.parametrize(
    "proposed",
    [
        "We file returns, rated ninety percent positive by eighty clients.",
        "We file returns with sixty experts.",
        "We file returns for thousands of happy clients.",
        "We file returns and saved clients millions in refunds.",
        "We are a two-time award winner.",
        "We file returns at \u00bd price.",
        "We have twenty-five years of practice.",
        "We have served 50+ companies.",
    ],
)
def test_every_way_of_writing_a_number_is_checked(proposed: str) -> None:  # B1
    result = guard(BASE, BASE + " " + proposed)
    assert result.verdict == "placeholder", (proposed, result.reasons)
    assert STAT in result.text


def test_number_words_are_read_as_one_value() -> None:
    assert [c.value for c in claims("twenty-five years, two thousand five hundred clients")] == [
        25,
        2500,
    ]


@pytest.mark.parametrize(
    "marks", [("'", "'"), ("\u2018", "\u2019"), ("\u00ab", "\u00bb"), ("\u201e", "\u201c")]
)
def test_quotations_in_any_mark_are_checked(marks: tuple[str, str]) -> None:  # B2
    opening, closing = marks
    result = guard(BASE, f"Clients say {opening}the best tax firm we have used{closing} about us.")
    assert QUOTE in result.text and "best tax firm" not in result.text


def test_apostrophes_are_not_quotations() -> None:
    result = guard(BASE, "Our clients' returns are filed in Lahore, and it's simple.")
    assert QUOTE not in result.text


def test_an_invented_quotation_goes_whole_even_with_a_number() -> None:  # S3
    result = guard(BASE, 'A client said "we grew 40% in a month with them".')
    assert QUOTE in result.text and "grew" not in result.text


def test_swapped_prices_are_rejected() -> None:  # B3
    original = "Salaried returns cost Rs 5,000 and business returns cost Rs 8,000."
    swapped = validate(
        Edit(original, "Salaried returns cost Rs 8,000 and business returns cost Rs 5,000."),
        [Source(original)],
    )
    assert swapped.verdict == "rejected"
    reworded = validate(
        Edit(original, "For salaried returns it costs Rs 5,000; business returns cost Rs 8,000."),
        [Source(original)],
    )
    assert reworded.verdict == "accepted", reworded.reasons


@pytest.mark.parametrize(
    "proposed", ["Forbes ranks us highly. " + BASE, BASE[:-1] + "! Deloitte trained our staff."]
)
def test_a_name_at_a_sentence_start_is_checked(proposed: str) -> None:  # S1
    assert guard(BASE, proposed).verdict == "flagged"


def test_reordered_sentences_keep_their_names() -> None:  # S2
    source = [Source("We serve Lahore. Call us today.")]
    result = validate(
        Edit("We serve Lahore. Call us today.", "Call us today. We serve Lahore."), source
    )
    assert result.verdict == "accepted", result.reasons


def test_a_placeholder_written_by_the_model_is_not_accepted() -> None:  # S4
    assert guard(BASE, BASE + " Results: [ADD VERIFIED STAT] faster.").verdict == "placeholder"


@pytest.mark.parametrize(
    ("original", "proposed"),
    [
        ("Our fee for a return is Rs 5,000.", "Our fee is Rs 5,000 per month."),
        ("Returns take 3 weeks.", "Returns take 3 weeks or more."),
        ("We have served 1,200 clients since 2015.", "We have served 1,200 clients every month."),
        (
            "We have served 1,200 clients since 2015.",
            "We served fewer than 1,200 clients since 2015.",
        ),
    ],
)
def test_a_changed_frame_around_a_kept_number_is_not_accepted(
    original: str, proposed: str
) -> None:  # S5
    assert guard(original, proposed).verdict == "rejected"


@pytest.mark.parametrize(
    ("original", "proposed"),
    [
        ("Call 0300-1234567.", "Call 0300 123 4567."),
        ("Call 0300-1234567.", "Call +92 300 1234567."),
        ("Visit https://zafar.pk/tax.", "Visit http://ZAFAR.pk/tax/ to start."),
    ],
)
def test_reformatted_contacts_are_kept(original: str, proposed: str) -> None:  # S6
    assert guard(original, proposed).verdict == "accepted"


def test_one_as_an_article_is_not_a_claim() -> None:  # N1
    assert guard("", "One client told us the service was quick.").verdict == "accepted"
    assert guard("", "Returns are filed in one day.").verdict == "placeholder"


@pytest.mark.parametrize("proposed", ["...", "\u200b", "\x00"])
def test_an_edit_without_words_is_rejected(proposed: str) -> None:  # N2
    assert guard(BASE, proposed).verdict == "rejected"


def test_long_hostile_input_is_checked_quickly() -> None:  # S7
    page = " ".join(
        f"We filed {i} returns for {i * 3} clients in {1990 + i % 30}." for i in range(1500)
    )
    started = time.monotonic()
    validate(Edit(page[:50_000], page[:50_000]), [Source(page)])
    for hostile in ("1-" * 25_000, "a." * 25_000, "Aa.-" * 12_500):
        validate(Edit("", hostile + "@x"), [Source(hostile)])
    assert time.monotonic() - started < 10


# Second review (D-060): bypasses found after the first round of fixes. ------------------------

REVIEW_PAGE = (
    "We have 15 staff and 200 clients in Lahore. Salaried returns cost Rs 5,000 and business "
    "returns cost Rs 8,000. Call 0300 1234567 or email info@zafarco.pk. Visit zafarco.pk for "
    "details. We have worked since 2010. Lahore office 0300 1234567, Karachi office 0321 7654321."
)


def checked(original: str, proposed: str) -> str:
    return validate(Edit(original, proposed), [Source(REVIEW_PAGE)]).verdict


@pytest.mark.parametrize(
    "proposed",
    [
        "a client told us \u2018the team\u2019s work saved me a lot of stress\u2019 last year.",
        "a client told us 'the team's work saved me a lot of stress' last year.",
        "They said \u201dbest firm in town\u201d.",
        "They said \u201abest firm in town\u2018.",
        "They said \u300ebest firm in town\u300f.",
        "They said \uff02best firm in town\uff02.",
        'They said "best firm\nin town".',
        'They said "best firm in town.',
    ],
)
def test_more_invented_quotations_are_replaced(proposed: str) -> None:  # R2-1
    result = validate(Edit("", proposed), [Source(REVIEW_PAGE)])
    assert result.verdict == "placeholder" and QUOTE in result.text
    assert "best firm" not in result.text and "saved me" not in result.text


@pytest.mark.parametrize(
    "proposed",
    [
        "Salaried returns cost Rs 5,000/month.",
        "Salaried returns cost Rs 5,000 monthly.",
        "Salaried returns cost Rs 5,000/yr.",
        "Salaried returns cost Rs 5,000 per annum.",
        "Salaried returns cost from Rs 5,000.",
        "Salaried returns start at Rs 5,000.",
        "Salaried returns cost Rs 5,000 onwards.",
        "Salaried returns cost as low as Rs 5,000.",
    ],
)
def test_a_changed_price_frame_is_rejected(proposed: str) -> None:  # R2-2
    assert checked("Salaried returns cost Rs 5,000.", proposed) == "rejected"
    assert checked("", proposed) == "placeholder"


@pytest.mark.parametrize(
    ("original", "proposed", "verdict"),
    [
        ("Visit zafarco.pk for details.", "Visit zafarandco.pk for details.", "rejected"),
        ("Visit zafarco.pk for details.", "Visit our website for details.", "rejected"),
        ("", "Visit zafar-tax.com for details.", "rejected"),
        ("Visit zafarco.pk for details.", "For details, visit www.zafarco.pk.", "accepted"),
    ],
)
def test_bare_domains_are_protected(original: str, proposed: str, verdict: str) -> None:  # R2-3
    assert checked(original, proposed) == verdict


@pytest.mark.parametrize(
    "proposed",
    [
        "Over the years, fifty of our clients renewed with us.",
        "Our team has grown to fifty.",
        "A hundred of our clients renewed.",
        "Hamare nabbay feesad clients khush hain.",
        "Hum paanch saal se kaam kar rahe hain.",
        "We have over a decade of experience.",
        "We file twice as fast.",
        "Returns are ready within a fortnight.",
    ],
)
def test_number_words_without_a_unit_are_claims(proposed: str) -> None:  # R2-4, R2-6
    assert checked("", proposed) == "placeholder"


@pytest.mark.parametrize(
    ("proposed", "verdict"),
    [
        ("How much does a company tax return cost? It costs Rs 8,000.", "placeholder"),
        ("Returns for companies cost Rs 5,000.", "placeholder"),
        ("Business returns cost Rs 8,000.", "accepted"),
        ("A salaried return costs Rs 5,000.", "accepted"),
    ],
)
def test_a_price_stays_with_its_service(proposed: str, verdict: str) -> None:  # R2-5
    assert checked("", proposed) == verdict


def test_a_price_list_with_colons() -> None:  # R2-7
    listed = "Salaried: Rs 5,000. Business: Rs 8,000."
    assert validate(Edit(listed, listed), [Source(listed)]).verdict == "accepted"
    swapped = "Salaried: Rs 8,000. Business: Rs 5,000."
    assert validate(Edit(listed, swapped), [Source(listed)]).verdict == "rejected"


def test_contacts_stay_with_their_office() -> None:  # R2-8
    original = "Lahore office 0300 1234567, Karachi office 0321 7654321."
    swapped = "Lahore office 0321 7654321, Karachi office 0300 1234567."
    reordered = "Karachi office 0321 7654321, Lahore office 0300 1234567."
    assert checked(original, swapped) == "rejected"
    assert checked(original, reordered) == "accepted"


@pytest.mark.parametrize(
    ("original", "proposed"),
    [
        ("We have worked since 2010.", "Our firm has been working since 2010."),
        ("", "Based in Lahore, we file returns."),
        ("", "Typically we file returns quickly."),
    ],
)
def test_ordinary_rewrites_are_accepted(original: str, proposed: str) -> None:  # R2-9
    assert checked(original, proposed) == "accepted"


@pytest.mark.parametrize(
    "hostile", ["\u2018a\u2019" * 12_000, '"q' * 25_000, "0300 " * 10_000, "'a' " * 12_000]
)
def test_more_hostile_input_is_checked_quickly(hostile: str) -> None:  # R2-10
    started = time.monotonic()
    validate(Edit(hostile, hostile), [Source(hostile)])
    assert time.monotonic() - started < 5


# Third review (D-060): new blocks, frames written any way, more marks and domains. -------------

TWO_PRICES = (
    "Salaried returns cost Rs 5,000 and business returns cost Rs 8,000. Lahore office "
    "0300 1234567, Karachi office 0321 7654321. Visit zafarco.pro for details."
)
FRAMES = [
    "Rs 5,000 per quarter", "Rs 5,000 quarterly", "Rs 5,000 per calendar month",
    "Rs 5,000, billed monthly", "Rs 5,000, paid every month", "Rs 5,000 (monthly)",
    "Rs 5,000 p.m.", "a monthly Rs 5,000", "carry a monthly fee of Rs 5,000",
    "Rs 5,000 per person", "Rs 5,000 per visit", "begin at Rs 5,000", "a minimum Rs 5,000",
    "Rs 5,000 excluding tax", "Rs 5,000 mahana", "har mahine Rs 5,000", "Rs 5,000 se shuru",
]  # fmt: skip


def third(original: str, proposed: str) -> str:
    return validate(Edit(original, proposed), [Source(TWO_PRICES)]).verdict


def test_a_new_block_cannot_swap_prices_or_offices() -> None:  # R3-1, R3-2
    assert third("", "Salaried returns cost Rs 8,000 and business returns cost Rs 5,000.") == (
        "placeholder"
    )
    assert third("", "Salaried returns cost Rs 5,000 and business returns cost Rs 8,000.") == (
        "accepted"
    )
    assert third("", "Lahore office 0321 7654321, Karachi office 0300 1234567.") == "rejected"
    assert third("", "Karachi office 0321 7654321, Lahore office 0300 1234567.") == "accepted"


@pytest.mark.parametrize("frame", FRAMES)
def test_a_price_may_not_gain_a_frame_word(frame: str) -> None:  # R3-3
    assert third("Salaried returns cost Rs 5,000.", f"Salaried returns cost {frame}.") == (
        "rejected"
    )
    assert third("", f"Salaried returns cost {frame}.") == "placeholder"


def test_a_price_keeps_its_frame_across_clauses() -> None:  # R3-3
    original = "Salaried returns cost Rs 5,000."
    assert third(original, "A salaried return costs Rs 5,000.") == "accepted"
    assert third(original, "Salaried returns cost Rs 5,000, and are filed fast.") == "accepted"


@pytest.mark.parametrize(
    "proposed",
    [
        "a client told us \u2018the team saved me a lot of stress'",
        "a client told us 'the team saved me a lot of stress\u2019 today",
        "a client told us \u2018the team saved me a lot of stress.",
        "a client told us \u2039the team saved me a lot of stress.",
        "a client told us \u201bthe team saved me\u2019 a lot",
        "a client told us \u201fthe team saved me\u201d a lot",
        "a client told us \u2033the team saved me\u2033 a lot",
        "a client told us `the team saved me` a lot",
    ],
)
def test_mixed_and_rare_quotation_marks(proposed: str) -> None:  # R3-4
    result = validate(Edit("", proposed), [Source(TWO_PRICES)])
    assert result.verdict == "placeholder" and "saved me" not in result.text


def test_an_inch_mark_is_not_a_quotation() -> None:  # R3 nit
    result = validate(Edit("", 'We print 12" posters for shops.'), [Source(TWO_PRICES)])
    assert QUOTE not in result.text and "posters for shops" in result.text


@pytest.mark.parametrize(
    ("original", "proposed"),
    [
        ("Visit zafarco.pro for details.", "Visit zafarandco.pro for details."),
        ("", "Visit zafar.services for details."),
        ("", "Visit zafar-tax.xyz for details."),
    ],
)
def test_any_top_level_domain_is_protected(original: str, proposed: str) -> None:  # R3-5
    assert third(original, proposed) == "rejected"


def test_file_names_and_missing_spaces_are_not_links() -> None:  # R3-5
    assert third("", "We file returns fast. Call us today.") == "accepted"
    assert "url:" not in " ".join(protected("Send report.pdf or use Node.js."))


@pytest.mark.parametrize(
    "hostile",
    ["\u201ea" * 25_000, "\u2018a" * 25_000, '"a' * 25_000, "Rs 5,000 per month, " * 2500],
)
def test_unclosed_marks_and_many_prices_are_checked_quickly(hostile: str) -> None:  # R3-7
    started = time.monotonic()
    validate(Edit(hostile, hostile), [Source(hostile)])
    assert time.monotonic() - started < 5


# Fourth review (D-060): frames are read only beside a price, and must be equal. ----------------


@pytest.mark.parametrize(
    "original",
    [
        "Salaried returns cost Rs 5,000 excluding tax.",
        "Salaried returns cost Rs 5,000 per visit.",
        "Salaried returns need a Rs 5,000 deposit.",
        "Salaried returns cost Rs 5,000 after a discount.",
    ],
)
def test_dropping_a_price_qualifier_is_caught(original: str) -> None:  # R4-1
    plain = "Salaried returns cost Rs 5,000."
    assert validate(Edit(original, plain), [Source(original)]).verdict == "rejected"
    assert validate(Edit("", plain), [Source(original)]).verdict == "placeholder"


@pytest.mark.parametrize(
    "proposed",
    [
        "We offer salaried returns for Rs 5,000.",
        "Each salaried return costs Rs 5,000.",
        "Rs 5,000 covers most salaried returns.",
        "A salaried return costs Rs 5,000.",
        "Salaried returns cost Rs 5,000 per return.",
    ],
)
def test_ordinary_price_rewordings_are_accepted(proposed: str) -> None:  # R4-2
    assert third("Salaried returns cost Rs 5,000.", proposed) == "accepted"


@pytest.mark.parametrize(
    "proposed",
    [
        "Get your salaried return filed from home for Rs 5,000.",
        "Low-cost salaried returns for Rs 5,000.",
        "Same-day salaried returns for Rs 5,000.",
        "Salaried returns cost Rs 5,000 \u2014 more affordable than you think.",
        "Salaried returns cost Rs 5,000 including everything.",
        "Starting your salaried return costs Rs 5,000.",
        "Salaried returns cost Rs 5,000 this year.",
    ],
)
def test_new_words_beside_a_price_ask_the_owner(proposed: str) -> None:  # R6 (D-060)
    """Guard 2026-12-7: words beside a price that its source sentence lacks are for the owner to
    confirm ("same-day" and "this year" can be new facts); such an edit is never rejected."""
    assert third("Salaried returns cost Rs 5,000.", proposed) == "flagged"


@pytest.mark.parametrize(
    "proposed",
    [
        "Salaried returns cost Rs 5,000 this month.",
        "Salaried returns cost Rs 5,000 in March.",
        "Salaried returns cost Rs 5,000 while stocks last.",
        "Salaried returns cost Rs 5,000 as long as you book online.",
        "Salaried returns cost Rs 5,000 subject to documents.",
        "For new clients, salaried returns cost Rs 5,000.",
        "This month, salaried returns cost Rs 5,000.",
        "Until June, salaried returns cost Rs 5,000.",
        "New clients pay Rs 5,000 for salaried returns.",
        "Salaried returns cost Rs 5,000 to start.",
        "Salaried returns cost Rs 5,000 in installments.",
        "Salaried returns cost Rs 5,000, payable in advance.",
        "Salaried returns cost Rs 5,000 net.",
        "Salaried returns cost Rs 5,000 flat.",
        "Salaried returns are now Rs 5,000.",
        "Salaried returns cost Rs 5,000 for businesses.",
    ],
)
def test_a_condition_beside_a_price_is_never_accepted(proposed: str) -> None:  # R6-1 to R6-3
    assert third("Salaried returns cost Rs 5,000.", proposed) in ("rejected", "flagged")


# Fifth review (D-060): short qualifiers right beside a price. ---------------------------------


@pytest.mark.parametrize(
    "proposed",
    [
        "Salaried returns cost Rs 5,000 + tax.",
        "Salaried returns cost Rs 5,000 excl. tax.",
        "Salaried returns cost an extra Rs 5,000.",
        "Salaried returns cost an additional Rs 5,000.",
        "Salaried returns cost Rs 5,000 for the first month.",
        "Salaried returns cost Rs 5,000 for new clients only.",
        "Salaried returns cost Rs 5,000 only for new clients.",
        "Salaried returns cost Rs 5,000 for the first return.",
        "Salaried returns cost Rs 5,000 starting price.",
        "Salaried returns cost Rs 5,000 (starting).",
        "Salaried returns cost Rs 5,000 approx.",
        "Salaried returns cost Rs 5,000 se zyada.",
        "Salaried returns cost kam az kam Rs 5,000.",
    ],
)
def test_a_qualifier_beside_a_price_is_never_accepted(proposed: str) -> None:  # R5-1, R5-2, R5-4
    assert third("Salaried returns cost Rs 5,000.", proposed) in ("rejected", "flagged")


@pytest.mark.parametrize(
    "original",
    [
        "Salaried returns cost Rs 5,000 for the first year.",
        "Salaried returns cost Rs 5,000 for new clients.",
        "Salaried returns cost Rs 5,000 refundable.",
        "Clients save Rs 5,000 on salaried returns.",
    ],
)
def test_a_dropped_condition_is_never_accepted(original: str) -> None:  # R5-3
    verdict = validate(Edit(original, "Salaried returns cost Rs 5,000."), [Source(original)])
    assert verdict.verdict in ("rejected", "flagged")


# Seventh review (D-060): a bracket, colon or clause attached to a price. ----------------------

ATTACHED = [
    "Salaried returns cost Rs 5,000 (this month only).",
    "Salaried returns cost Rs 5,000 (limited offer).",
    "Salaried returns cost Rs 5,000 [June only].",
    "Salaried returns cost Rs 5,000; offer ends in June.",
    "Salaried returns cost Rs 5,000: a limited-time offer.",
    "Salaried returns cost Rs 5,000 and the offer ends in June.",
    "Salaried returns cost Rs 5,000 and that price is for new clients.",
    "Salaried returns cost Rs 5,000 but only until June.",
    "This month only: salaried returns cost Rs 5,000.",
    "New clients only: salaried returns cost Rs 5,000.",
    "Book this week and salaried returns cost Rs 5,000.",
]


@pytest.mark.parametrize("proposed", ATTACHED)
def test_an_attached_condition_is_never_accepted(proposed: str) -> None:  # R7-1
    assert third("Salaried returns cost Rs 5,000.", proposed) in ("rejected", "flagged")


@pytest.mark.parametrize("original", ATTACHED[:1] + ATTACHED[5:6] + ATTACHED[8:9] + ATTACHED[3:4])
def test_an_attached_condition_may_not_be_dropped(original: str) -> None:  # R7-2
    verdict = validate(Edit(original, "Salaried returns cost Rs 5,000."), [Source(original)])
    assert verdict.verdict in ("rejected", "flagged")


def test_a_clause_with_its_own_fact_is_not_the_price_s() -> None:  # R7 false alarms
    page = "A consultation costs Rs 2,500. Book online at https://shifa.example/book."
    edit = "Book a visit at https://shifa.example/book; a consultation costs Rs 2,500."
    assert validate(Edit("", edit), [Source(page)]).verdict == "accepted"


def test_many_prices_joined_by_and_are_checked_quickly() -> None:  # R7 performance
    text = "Rs 5,000 and " * 3800
    started = time.perf_counter()
    validate(Edit(text, "ok"), [Source(text)])
    assert time.perf_counter() - started < 2


# Eighth review (D-060): another service's price, and payment terms after "and". ---------------


@pytest.mark.parametrize("original", ["Salaried returns cost Rs 5,000.", ""])
@pytest.mark.parametrize(
    "proposed",
    [
        "Salaried and business returns cost Rs 5,000.",
        "Salaried returns cost Rs 5,000, as do business returns.",
        "Salaried returns cost Rs 5,000 and business returns cost the same.",
        "Salaried returns cost Rs 5,000 and business returns cost Rs 5,000.",
    ],
)
def test_a_price_is_not_given_to_another_service(original: str, proposed: str) -> None:  # R8-1
    assert third(original, proposed) != "accepted"


@pytest.mark.parametrize(
    "tail",
    [
        " and tax is charged on top.", " and you pay in advance.", " and it is non-refundable.",
        " but students pay less.", " but prices rise in July.", ", and late filings cost more.",
        " and we charge extra for late filings.", " lekin late filing par zyada.",
        " and it covers one person.", " and include a free consultation.",
    ],
)  # fmt: skip
def test_payment_terms_after_and_are_never_accepted(tail: str) -> None:  # R8-2
    assert third("Salaried returns cost Rs 5,000.", f"Salaried returns cost Rs 5,000{tail}") != (
        "accepted"
    )


def test_a_clause_about_the_service_stays_outside_the_price() -> None:  # R8 false alarms
    assert third("Salaried returns cost Rs 5,000.",
                 "Salaried returns cost Rs 5,000, and we file it fast.") == "accepted"  # fmt: skip


# Ninth review (D-060): correct rewrites of a passage with two prices. -------------------------

BOTH = "Salaried returns cost Rs 5,000 and business returns cost Rs 8,000."


@pytest.mark.parametrize(
    "proposed",
    [
        "We charge Rs 5,000 for salaried returns and Rs 8,000 for business returns.",
        "Business returns cost Rs 8,000 while salaried returns cost Rs 5,000.",
        "Fees: salaried returns Rs 5,000, business returns Rs 8,000.",
        "Salaried returns cost Rs 5,000, while business returns cost Rs 8,000.",
    ],
)
def test_two_prices_reworded_keep_their_services(proposed: str) -> None:  # R9
    assert validate(Edit(BOTH, proposed), [Source(BOTH)]).verdict == "accepted"


def test_two_prices_swapped_with_the_service_after_are_rejected() -> None:  # R9
    swapped = "We charge Rs 8,000 for salaried returns and Rs 5,000 for business returns."
    assert validate(Edit(BOTH, swapped), [Source(BOTH)]).verdict == "rejected"


# D-107: a qualifier moved to the front of the sentence is read like one after the price. ------

FRONTED = [Source("Business returns cost Rs 8,000 for the first year. Audits cost Rs 20,000.")]


def fronted(proposed: str, sources: list[Source] = FRONTED):  # type: ignore[no-untyped-def]
    return validate(Edit("", proposed), sources, reframed=True)


@pytest.mark.parametrize(
    "proposed",
    [
        "For the first year, a business return costs Rs 8,000.",
        "For the first year, business returns are Rs 8,000.",
    ],
)
def test_a_qualifier_moved_to_the_front_is_kept(proposed: str) -> None:
    assert fronted(proposed).verdict == "accepted"


def test_a_qualifier_moved_behind_the_price_is_kept() -> None:
    source = [Source("For new clients, a salaried return costs Rs 5,000.")]
    assert fronted("A salaried return costs Rs 5,000 for new clients.", source).verdict == (
        "accepted"
    )


@pytest.mark.parametrize(
    "proposed",
    [
        # A fronted qualifier that the evidence does not give this price.
        "For new clients, audits cost Rs 20,000.",
        "For the first year, audits cost Rs 20,000.",
        "Every month, audits cost Rs 20,000.",
        "Excluding tax, audits cost Rs 20,000.",
        # The qualifier the evidence gives the price, dropped.
        "Business returns cost Rs 8,000.",
    ],
)
def test_a_fronted_or_dropped_qualifier_is_not_accepted(proposed: str) -> None:
    assert fronted(proposed).verdict != "accepted"


@pytest.mark.parametrize(
    "text",
    [
        "In Lahore, returns cost Rs 5,000.",  # A place, not a frame.
        "For 20 years, returns have cost Rs 5,000.",  # A number of its own.
        "For students, we teach; fees are Rs 5,000.",  # Another clause.
    ],
)
def test_only_a_fronted_frame_of_the_same_clause_counts(text: str) -> None:
    (price,) = [c for c in claims(text) if c.kind == "currency"]
    assert price.frame == frozenset()


@pytest.mark.parametrize(
    ("source", "proposed"),
    [
        # Who the price is for, before the price in one and fronted in the other.
        (
            "A first visit for new clients costs Rs 3,000.",
            "For new clients, a first visit is Rs 3,000.",
        ),
        # A number between the qualifier and the price does not hide it.
        ("A trial class costs Rs 900 for 45 minutes.", "A trial class of 45 minutes is Rs 900."),
    ],
)
def test_a_qualifier_before_the_price_is_read_wherever_it_stands(
    source: str, proposed: str
) -> None:
    assert fronted(proposed, [Source(source)]).verdict == "accepted"


@pytest.mark.parametrize(
    ("source", "proposed"),
    [
        # Review of D-107: the words after one price, or another clause, never reach the next.
        (
            "A check-up costs Rs 3,000 for new patients, and a cleaning costs Rs 2,000.",
            "A cleaning costs Rs 2,000 for new patients.",
        ),
        (
            "Bookkeeping is Rs 3,000 for the first month, while a tax return costs Rs 5,000.",
            "A tax return costs Rs 5,000 for the first month.",
        ),
        (
            "We welcome new clients and a tax return costs Rs 5,000.",
            "A tax return costs Rs 5,000 for new clients.",
        ),
        (
            "For new clients, we sign quickly, and a tax return costs Rs 5,000.",
            "A tax return costs Rs 5,000 for new clients.",
        ),
        # Second review: prices joined without a clause break.
        (
            "A check-up is Rs 3,000 for new patients plus Rs 2,000 for X-rays.",
            "X-rays cost Rs 2,000 for new patients.",
        ),
        (
            "Fees: Rs 3,000 for new students with Rs 1,000 for books.",
            "Books cost Rs 1,000 for new students.",
        ),
        (
            "Check-ups are Rs 3,000 for new patients then cleanings Rs 2,000.",
            "Cleanings are Rs 2,000 for new patients.",
        ),
    ],
)
def test_a_qualifier_of_another_clause_is_not_this_price_s(source: str, proposed: str) -> None:
    assert fronted(proposed, [Source(source)]).verdict != "accepted"
    assert validate(Edit(source, proposed), [Source(source)], reframed=True).verdict != "accepted"


def test_a_qualifier_of_one_price_does_not_reach_the_next() -> None:
    (first, second) = [c for c in claims("A first visit costs Rs 3,000 and a cleaning Rs 4,500.")
                       if c.kind == "currency"]  # fmt: skip
    assert "intro" in first.frame
    assert "intro" not in second.frame


@pytest.mark.parametrize(
    "text", ["Typical projects differ.", "Past projects help.", "Choosing takes time."]
)
def test_an_ordinary_word_that_opens_a_sentence_is_not_a_name(text: str) -> None:  # D-142
    assert entities(text) == []


@pytest.mark.parametrize(
    ("text", "names"),
    [
        ("Past Deloitte clients agree.", ["Past Deloitte"]),
        ("Common App recommends us.", ["Common App"]),
        ("Match ranks us first.", ["Match"]),
        ("Better ranks us first.", ["Better"]),
        ("COMMON ranks us first.", ["COMMON"]),
    ],
)
def test_a_name_that_opens_a_sentence_is_still_checked(text: str, names: list[str]) -> None:
    assert entities(text) == names
