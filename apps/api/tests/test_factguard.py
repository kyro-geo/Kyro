"""The fact guard (Algorithm 6, BR-25, D-014, FR-4.2): UT-09, UT-13 to UT-17, FT-62, NF-18."""

from uuid import uuid4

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
