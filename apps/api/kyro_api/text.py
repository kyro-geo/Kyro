"""Finding names in text of any script, and checking that typed text is plain."""

from collections.abc import Iterable

# Urdu, Persian and other scripts need the zero-width non-joiner and joiner inside words, so they
# count as plain text. Every other invisible or control character does not (bidi overrides, for
# example, can make text read differently from what is stored).
JOINERS = "\u200c\u200d"
_NO_JOINERS = str.maketrans("", "", JOINERS)


def printable(char: str) -> bool:
    return char.isprintable() or char in JOINERS


def is_plain(text: str, *, lines: bool = False) -> bool:
    """One line of printable text (or several lines and tabs with `lines`), Urdu joiners allowed."""
    allowed = text.translate(_NO_JOINERS)
    if lines:
        allowed = allowed.replace("\n", "").replace("\t", "")
    return allowed.isprintable()


def fold(text: str) -> str:
    """Letters and digits of any script, in lower case, with single spaces."""
    return " ".join("".join(c if c.isalnum() else " " for c in text.casefold()).split())


def position(folded_text: str, name: str) -> int | None:
    """Where the name first stands as whole words in text that `fold` returned."""
    folded = fold(name)
    if not folded:
        return None
    found = f" {folded_text} ".find(f" {folded} ")
    return found if found >= 0 else None


def contains(text: str, names: Iterable[str]) -> bool:
    folded = fold(text)
    return any(position(folded, name) is not None for name in names)


def mentions(text: str, phrase: str) -> bool:
    """Every word of the phrase, in any order. "Accountant" counts for "accountants"."""
    known = {word.removesuffix("s") for word in fold(text).split()}
    words = fold(phrase).split()
    return bool(words) and all(word.removesuffix("s") in known for word in words)


def text_key(text: str) -> str:
    """A fact is stored once per brand under this key (evidence_items.text_key)."""
    return fold(text)[:300]
