"""Finding names in text of any script."""

from collections.abc import Iterable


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
