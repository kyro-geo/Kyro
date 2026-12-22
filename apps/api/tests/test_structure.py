"""Heading and entity description suggestions (FR-4.4, FT-37). Stored data only."""

from kyro_api.improve.structure import NAME, WHERE, suggest


def test_a_page_with_no_headings_gets_an_outline_instead_of_an_error() -> None:
    found = suggest(name="Zafar & Co.", category="Accountant", city="Lahore", title="Fees",
                    headings=[], questions=["how much is a tax return in lahore"])  # fmt: skip
    assert found.entity == "Zafar & Co. is an accountant in Lahore."
    assert [(h.level, h.text) for h in found.outline] == [
        (1, "Fees"), (2, "How much is a tax return in lahore?")]  # fmt: skip
    assert any("no headings" in note for note in found.notes)


def test_missing_facts_are_placeholders_never_guesses() -> None:
    found = suggest(name=None, category=None, city=None, title=None, headings=[], questions=[])
    assert NAME in found.entity and WHERE in found.entity
    assert found.outline[0].level == 1


def test_existing_headings_are_kept_and_not_repeated() -> None:
    found = suggest(name="Shop", category="Clinic", city="Lahore", title="t",
                    headings=[(1, "Dental care"), (2, "Prices?")],
                    questions=["prices", "Do you open on Sunday?"])  # fmt: skip
    assert [(h.level, h.text) for h in found.outline] == [
        (1, "Dental care"), (2, "Do you open on Sunday?")]  # fmt: skip
    two = suggest(name="S", category="C", city="L", title="t",
                  headings=[(1, "A"), (1, "B")], questions=[])  # fmt: skip
    assert two.notes and not two.outline
