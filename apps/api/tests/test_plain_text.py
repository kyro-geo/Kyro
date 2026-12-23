"""Typed text may hold the joiners Urdu needs, and no other invisible or control character."""

import pytest
from kyro_api.brands import Profile
from kyro_api.improve.export import _paragraph
from kyro_api.text import is_plain
from kyro_api.weekly import _plain
from pydantic import ValidationError

ZWNJ = "\u200c"
# "Gulberg ki behtareen bakery" with a non-joiner inside a word, as Urdu keyboards type it.
URDU = f"گلبرگ کی بہترین بیکر{ZWNJ}ی"


def test_urdu_with_joiners_is_plain() -> None:
    assert is_plain(URDU)
    assert is_plain("ab\u200dc")
    assert is_plain(f"{URDU}\n\tline two", lines=True)


@pytest.mark.parametrize(
    "text",
    [
        "a\nb",  # A line break where one line is asked for.
        "a\x00b",
        "a\u202eb",  # Right-to-left override: text that reads differently from what is stored.
        "a\u2066b",
        "a\ufeffb",
    ],
)
def test_other_invisible_characters_are_not(text: str) -> None:
    assert not is_plain(text)


def test_a_profile_keeps_urdu_names() -> None:
    profile = Profile(name=URDU, category="bakery", aliases=[URDU])
    assert profile.name == URDU
    with pytest.raises(ValidationError, match="plain text"):
        Profile(name="Bake\u202eHouse", category="bakery")


def test_exports_and_emails_keep_the_joiner() -> None:
    assert ZWNJ in _paragraph(URDU)
    assert ZWNJ in _plain(URDU)
    assert "\u202e" not in _paragraph("a\u202eb")
