"""Reddit reply drafts and their live checks (FR-7.8, BR-25, BR-38, BR-39, UC-28, FT-89, D-090).

A reply is short, opens with a disclosure line, has no link, and states only facts from the
evidence store. Without a pasted comment it is built from the thread title and the question,
and labelled "based on the title; read the thread first". Kyro never posts it.
"""

import re
from collections.abc import Sequence
from difflib import SequenceMatcher

from kyro_api.improve.pack import Evidence
from kyro_api.offsite.drafting import BrandFacts, Check, Language, listing_checks

MIN_CHARS, MAX_CHARS = 60, 1_200  # "Short" (FR-7.8): a few sentences, never a wall of text.
DUPLICATE_SIMILARITY = 0.9  # Similarity from which two replies count as the same text.
MIN_PASTE = 20  # Characters: less is not a comment to answer.
TITLE_NOTE = "Based on the thread title and your question: read the thread before you post."

# The fixed sentences, by language. The disclosure comes first, always (BR-39).
_DISCLOSURE = {
    "en": "Disclosure: I work with {name}{where}.",
    "ur-Latn": "Disclosure: mera taalluq {name}{where} se hai.",
    "ur": "اعلان: میرا تعلق {name}{where} سے ہے\u06d4",
}
_WHERE = {"en": " in {city}", "ur-Latn": " ({city})", "ur": " ({city})"}
_CLOSING = {
    "en": "Happy to answer questions here.",
    "ur-Latn": "Yahan sawalon ka jawab dene mein khushi hogi.",
    "ur": "یہاں سوالات کے جواب دینے میں خوشی ہوگی\u06d4",
}
_NO_FACTS = "[ADD YOUR ANSWER FROM YOUR OWN EXPERIENCE]"
# Capitalised words of the fixed sentences: they are not names for the fact guard.
_FIXED = tuple(sorted({w for t in (*_DISCLOSURE.values(), *_CLOSING.values())
                       for w in re.findall(r"\b[A-Z][a-z]+\b", t)}))  # fmt: skip
_DISCLOSED = re.compile(
    r"(?i)\b(?:disclosure|i work (?:with|at|for)|i(?:'|\u2019)?m (?:with|from)|i own|"
    r"affiliated|taalluq)\b|اعلان|میرا تعلق"
)
_LINK = re.compile(r"(?i)\bhttps?://|\bwww\.|\b[\w-]+\.(?:com|pk|net|org|io|co)(?:\.[a-z]{2})?\b")


def reply(brand: BrandFacts, facts: Sequence[str], language: Language) -> str:
    where = _WHERE[language].format(city=brand.city) if brand.city else ""
    lines = [_DISCLOSURE[language].format(name=brand.name, where=where)]
    lines.append(" ".join(facts) if facts else _NO_FACTS)
    lines.append(_CLOSING[language])
    return "\n\n".join(lines)


def based_on_title(paste: str) -> bool:
    return len(paste.strip()) < MIN_PASTE


def reply_checks(
    body: str,
    evidence: Sequence[Evidence],
    brand: BrandFacts,
    names: Sequence[str],
    others: Sequence[str],
) -> list[Check]:
    """FR-7.8, FT-89. `others` are the brand's other Reddit replies."""
    facts, claims, placeholders = listing_checks(body, evidence, brand, [*names, *_FIXED])
    # The link check is its own: a link is refused even when the site has it (no link by default).
    no_link = not _LINK.search(body) and brand.domain.lower() not in body.lower()
    same = next((o for o in others if SequenceMatcher(None, o.strip(), body.strip()).ratio()
                 >= DUPLICATE_SIMILARITY), None)  # fmt: skip
    length = len(body.strip())
    return [
        Check("disclosure", "Disclosure present", bool(_DISCLOSED.search(body))),
        facts,
        claims,
        placeholders,
        Check("link", "No link included", no_link),
        Check("length", "Reasonable length", MIN_CHARS <= length <= MAX_CHARS,
              f"{length} characters" if not MIN_CHARS <= length <= MAX_CHARS else None),
        Check("duplicate", "Not a duplicate of an earlier draft", same is None),
    ]  # fmt: skip
