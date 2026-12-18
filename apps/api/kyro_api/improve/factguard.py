"""The fact guard: edit validation (FR-4.2, FR-4.8, Algorithm 6, BR-25, D-014, D-060).

Every edit a model proposes is checked here before anyone sees it, and the code decides, not the
model. Allowed sources are the page being rewritten and the brand's live evidence.

- A number (a price, a percentage, a year, a count or a duration) stays only when a source states
  the same claim: the same value, the same currency, and the same unit or enough of the same
  words around it (D-014: "a number must match the same claim"). Otherwise it is replaced by
  `[ADD VERIFIED STAT]` and the edit becomes a placeholder.
- A quotation stays only when a source contains it word for word; otherwise `[ADD VERIFIED QUOTE]`.
- A name that no source and not the original contains flags the edit.
- A link, an email address, a phone number or a price of the original must stay as it is, and an
  edit may not add one that no source has: either rejects the edit.
- Key points: every number, protected element and name of the original is kept, or the edit is
  rejected (dropped or contradicted).
- A weak meaning match, a flipped negation, or an edit far longer than the original flags it.

Outcomes, strongest first: rejected, flagged, placeholder, accepted. An accepted edit never holds
a number or quotation that no source supports (NF-18).
"""

import re
import unicodedata
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from typing import Literal
from uuid import UUID

from kyro_api.text import fold

GUARD_VERSION = "2026-12-1"
STAT = "[ADD VERIFIED STAT]"
QUOTE = "[ADD VERIFIED QUOTE]"
PLACEHOLDERS = (STAT, QUOTE)
# Design defaults, to calibrate on labelled edits (CLAUDE.md 3.5).
MEANING_MIN = 0.55  # Cosine similarity of the edit and the original.
LENGTH_FACTOR, LENGTH_SLACK = 2.0, 60  # An edit may be twice as long, plus 60 words.
ADDITION_MAX_WORDS = 180  # A new block (summary, FAQ answer) with no original.
# Words around a number that a source must share when units cannot be compared. A price already
# names its currency, so one shared word is enough there.
SHARED_WORDS = {"currency": 1, "percent": 2, "year": 2, "count": 2}

Verdict = Literal["accepted", "placeholder", "flagged", "rejected"]
_RANK: dict[Verdict, int] = {"accepted": 0, "placeholder": 1, "flagged": 2, "rejected": 3}

_CURRENCY = {"rs": "pkr", "rs.": "pkr", "pkr": "pkr", "rupees": "pkr", "$": "usd",
             "usd": "usd", "\u00a3": "gbp", "gbp": "gbp", "\u20ac": "eur", "eur": "eur",
             "aed": "aed"}  # fmt: skip
_SCALE = {"k": 1e3, "thousand": 1e3, "lakh": 1e5, "lac": 1e5, "lakhs": 1e5, "million": 1e6,
          "m": 1e6, "crore": 1e7, "crores": 1e7, "billion": 1e9, "bn": 1e9}  # fmt: skip
_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
          "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20,
          "thirty": 30, "forty": 40, "fifty": 50, "hundred": 100, "dozen": 12}  # fmt: skip
_NUMBER = re.compile(
    r"(?P<cur>(?:\b(?:rs\.?|pkr|usd|gbp|eur|aed)|[$\u00a3\u20ac])\s?)?"
    r"(?P<num>\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?"
    r"|\b(?:" + "|".join(_WORDS) + r")\b)"
    r"(?P<pct>\s?(?:%|\bper\s?cent\b|\bpercent\b))?"
    r"(?P<scale>\s?(?:k|thousand|lakhs?|lac|million|m|crores?|billion|bn)\b)?"
    r"(?P<after>\s?(?:rupees|pkr)\b)?",
    re.IGNORECASE,
)
_QUOTE = re.compile(r"[\"\u201c\u201e]([^\"\u201c\u201d\u201e]{3,400})[\"\u201d]")
_URL = re.compile(r"\bhttps?://[^\s<>\"')]+|\bwww\.[^\s<>\"')]+", re.IGNORECASE)
_EMAIL = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")
_PHONE = re.compile(r"(?<![\w])(?:\+\d{1,3}[\s-]?)?(?:\(?\d{2,5}\)?[\s-]?){2,4}\d{3,4}(?![\w])")
_ENTITY = re.compile(
    r"\b(?:[A-Z][a-z'&.-]+|[A-Z]{2,}[a-z]?)(?:\s+(?:&\s+)?(?:[A-Z][a-z'&.-]+|[A-Z]{2,}[a-z]?))*"
)
_SENTENCE_END = re.compile(r"(?<=[.!?:\u06d4\u061f])\s+|\n+")
_NEGATION = {"not", "no", "never", "without", "cannot", "dont", "doesnt", "isnt", "arent",
             "wont", "nahi", "nahin", "na"}  # fmt: skip
_STOP = {"the", "and", "for", "with", "from", "that", "this", "our", "your", "you", "are", "was",
         "were", "has", "have", "will", "can", "all", "any", "per", "each", "into", "more",
         "than", "its", "their", "they", "them", "who", "what", "when", "how", "about", "over",
         "also", "only", "just", "most", "very", "out", "not", "but", "may", "after", "before",
         "within", "upto", "least", "start", "starts", "takes", "take", "around", "ke",
         "ki", "ka", "aur", "hai", "hain", "se", "mein", "ko", "of", "in", "on", "to", "at", "by",
         "or", "an", "is", "be", "as", "it", "so", "if"}  # fmt: skip
# Capitalized words that are not names.
_COMMON = {"monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
           "january", "february", "march", "april", "may", "june", "july", "august",
           "september", "october", "november", "december", "faq", "faqs", "i", "q", "a", "we",
           "our", "you", "your", "the", "add", "verified", "stat", "quote", "it", "this", "if",
           "yes", "no", "ai", "am", "pm", "ltd", "pvt", "inc", "co", "rs", "pkr", "usd", "gbp",
           "eur", "aed"}  # fmt: skip


@dataclass(frozen=True)
class Source:
    """A text that generated content may rely on: the page, or one evidence item."""

    text: str
    evidence_id: UUID | None = None


@dataclass(frozen=True)
class Claim:
    kind: Literal["currency", "percent", "year", "count"]
    value: float
    currency: str | None
    unit: str | None  # The word after the number, folded and singular, if it is a word.
    start: int
    end: int
    sentence: str


@dataclass
class KeyPoints:
    """FR-4.2: each key fact of the original, and what the edit did with it."""

    kept: list[str] = field(default_factory=list)
    dropped: list[str] = field(default_factory=list)
    contradicted: list[str] = field(default_factory=list)
    blocked: int = 0  # Unsupported numbers and quotations replaced by a placeholder.


@dataclass
class Result:
    verdict: Verdict
    text: str  # The edit with placeholders in place of unsupported claims.
    reasons: list[str]
    key_points: KeyPoints

    @property
    def reason(self) -> str | None:
        return "; ".join(self.reasons) or None


@dataclass(frozen=True)
class Edit:
    original: str  # Empty for an addition, such as a new summary or an FAQ answer.
    proposed: str
    evidence_refs: Sequence[UUID] = ()


# Reading numbers -------------------------------------------------------------------------------


def _digits(text: str) -> str:
    """Any script's digits as ASCII, so Urdu and Arabic digits compare with Latin ones."""
    return "".join(
        str(unicodedata.digit(c)) if c.isdigit() and not c.isascii() else c for c in text
    )


def _singular(word: str) -> str:
    return word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith("ss") else word


def _sentence_of(text: str, start: int) -> str:
    begin = max((m.end() for m in _SENTENCE_END.finditer(text, 0, start)), default=0)
    end_match = _SENTENCE_END.search(text, start)
    return text[begin : end_match.start() if end_match else len(text)]


def claims(text: str) -> list[Claim]:
    """Numbers stated as facts. Digits inside a link, an email address or a phone number are
    not: those are protected elements, checked whole."""
    text = _digits(text)
    skip = [m.span() for pattern in (_URL, _EMAIL) for m in pattern.finditer(text)]
    skip += [m.span() for m in _PHONE.finditer(text) if _is_phone(m.group(0))]
    found = []
    for match in _NUMBER.finditer(text):
        if any(start <= match.start() < end for start, end in skip):
            continue
        raw = match.group("num").lower().replace(",", "")
        value = float(_WORDS[raw]) if raw in _WORDS else float(raw)
        scale = (match.group("scale") or "").strip().lower()
        currency = (match.group("cur") or "").strip().lower() or (
            match.group("after") or ""
        ).strip().lower()
        if scale == "m" and not currency:
            continue  # "5 m" is more often metres than millions.
        value *= _SCALE.get(scale, 1)
        if match.group("pct"):
            kind: Literal["currency", "percent", "year", "count"] = "percent"
        elif currency:
            kind = "currency"
        elif raw not in _WORDS and raw.isdigit() and len(raw) == 4 and 1900 <= value <= 2099:
            kind = "year"
        else:
            kind = "count"
        if raw in _WORDS and kind == "count" and not _unit_after(text, match.end()):
            continue  # "one of the best" is not a claim; "three weeks" is.
        found.append(
            Claim(
                kind, value, _CURRENCY.get(currency) if currency else None,
                _unit_after(text, match.end()), match.start(), match.end(),
                _sentence_of(text, match.start()),
            )
        )  # fmt: skip
    return found


def _unit_after(text: str, end: int) -> str | None:
    word = re.match(r"\s*([^\W\d_]+)", text[end:])
    if not word:
        return None
    folded = _singular(fold(word.group(1)))
    return None if not folded or folded in _STOP else folded


def _words(text: str) -> set[str]:
    return {
        _singular(w)
        for w in fold(_digits(text)).split()
        if len(w) >= 3 and w not in _STOP and not w.isdigit()
    }


def _same_claim(claim: Claim, other: Claim) -> bool:
    if (claim.kind, claim.currency) != (other.kind, other.currency):
        return False
    if abs(claim.value - other.value) > 1e-9 * max(1.0, abs(claim.value)):
        return False
    if claim.unit and other.unit:
        return claim.unit == other.unit
    shared = (_words(claim.sentence) & _words(other.sentence)) - {claim.unit, other.unit}
    return len(shared) >= SHARED_WORDS[claim.kind]


def _supported(claim: Claim, sources: Sequence[list[Claim]]) -> bool:
    return any(_same_claim(claim, other) for found in sources for other in found)


# Names, quotations and protected elements -----------------------------------------------------


def _contains(haystack: str, needle: str) -> bool:
    folded = fold(needle)
    return bool(folded) and f" {folded} " in f" {fold(haystack)} "


def entities(text: str) -> list[str]:
    """Capitalized names and acronyms, except a capital that only starts a sentence."""
    out = []
    for match in _ENTITY.finditer(text):
        name = match.group(0).strip(" .'-&")
        before = text[: match.start()].rstrip()
        if (not before or before[-1] in '.!?:\n\u06d4\u061f"\u201c') and not (
            name.split()[0].isupper()
        ):
            name = name.partition(" ")[2].strip(" .'-&")  # The capital may only start a sentence.
        if name and [w for w in fold(name).split() if w not in _COMMON]:
            out.append(name)
    return out


def _is_phone(found: str) -> bool:
    return len(re.sub(r"\D", "", found)) >= 7


def protected(text: str) -> dict[str, str]:
    """Links, email addresses and phone numbers, each by a key that ignores formatting."""
    out = {}
    for match in _URL.finditer(text):
        url = match.group(0).rstrip(".,;:!?")
        out["url:" + url.lower().removeprefix("https://").removeprefix("http://").rstrip("/")] = url
    for match in _EMAIL.finditer(text):
        out["email:" + match.group(0).lower()] = match.group(0)
    for match in _PHONE.finditer(_digits(text)):
        if _is_phone(match.group(0)):
            out["phone:" + re.sub(r"\D", "", match.group(0))[-10:]] = match.group(0).strip()
    return out


def _negated(sentence: str) -> bool:
    expanded = re.sub(r"n[\'\u2019]t\b", " not", sentence, flags=re.IGNORECASE)
    return sum(w in _NEGATION for w in fold(expanded).split()) % 2 == 1


def _sentences(text: str) -> list[str]:
    return [s for s in _SENTENCE_END.split(text) if s.strip()]


def _describe(claim: Claim, text: str) -> str:
    text = _digits(text)
    unit = re.match(r"\s*[^\W\d_]+", text[claim.end :]) if claim.unit else None
    return text[claim.start : claim.end + (unit.end() if unit else 0)].strip()


# The check ------------------------------------------------------------------------------------


def validate(
    edit: Edit,
    sources: Sequence[Source],
    *,
    names: Iterable[str] = (),
    similarity: Callable[[str, str], float] | None = None,
) -> Result:
    """Algorithm 6 for one edit. `sources` are the page and the live evidence; `names` are the
    brand's own names, which an edit may always use."""
    reasons: dict[Verdict, list[str]] = {"rejected": [], "flagged": [], "placeholder": []}
    keys = KeyPoints()
    allowed_ids = {s.evidence_id for s in sources if s.evidence_id}
    proposed = _digits(edit.proposed).strip()
    original = _digits(edit.original)

    if not proposed:
        return Result("rejected", "", ["The edit is empty."], keys)
    unknown_refs = [ref for ref in edit.evidence_refs if ref not in allowed_ids]
    if unknown_refs:
        reasons["rejected"].append("It cites evidence that is not in your evidence list.")

    source_texts = [s.text for s in sources] + [edit.original]
    source_claims = [claims(text) for text in source_texts]

    # Numbers: keep only claims that a source states; replace the others, last first.
    text = proposed
    unsupported = [c for c in claims(text) if not _supported(c, source_claims)]
    for claim in sorted(unsupported, key=lambda c: -c.start):
        text = text[: claim.start] + STAT + text[claim.end :]
    if unsupported:
        reasons["placeholder"].append(
            f"{len(unsupported)} unsupported number{'s' if len(unsupported) > 1 else ''} "
            f"replaced: {', '.join(_describe(c, proposed) for c in unsupported[:3])}."
        )
    # Quotations: only word for word from a source.
    quoted = [m for m in _QUOTE.finditer(text) if STAT not in m.group(1)]
    missing = [m for m in quoted if not any(_contains(s, m.group(1)) for s in source_texts)]
    for match in sorted(missing, key=lambda m: -m.start()):
        text = text[: match.start()] + QUOTE + text[match.end() :]
    if missing:
        reasons["placeholder"].append(
            f"{len(missing)} quotation{'s' if len(missing) > 1 else ''} not found in your "
            "evidence replaced."
        )
    keys.blocked = len(unsupported) + len(missing)

    # Names that nothing supports.
    known = [*source_texts, *names]
    new_names = [
        name
        for name in dict.fromkeys(entities(text))
        if not any(_contains(k, name) for k in known)
        and not all(any(_contains(k, w) for k in known) for w in fold(name).split())
    ]
    if new_names:
        reasons["flagged"].append(
            "Names "
            + ", ".join(f"\u201c{n}\u201d" for n in new_names[:3])
            + ", which your evidence does not mention."
        )

    # Protected elements: unchanged, and none added without a source.
    before, after = protected(original), protected(text)
    if set(before) - set(after):
        reasons["rejected"].append(
            "It changes or removes a link, email address or phone number of the original."
        )
    in_sources = {key for s in sources for key in protected(s.text)}
    if set(after) - set(before) - in_sources:
        reasons["rejected"].append("It adds a link or contact detail that is not on your site.")

    # Key points of the original.
    after_claims = claims(proposed)  # Before placeholders, to tell a changed value from a gap.
    for claim in claims(original):
        label = _describe(claim, original)
        if any(_same_claim(claim, other) or _same_value(claim, other) for other in after_claims):
            keys.kept.append(label)
        elif any(_conflicts(claim, other) for other in after_claims):
            keys.contradicted.append(label)
        else:
            keys.dropped.append(label)
        if claim.kind == "currency" and label not in keys.kept:
            reasons["rejected"].append(f"It changes a price of the original ({label}).")
    for name in dict.fromkeys(entities(original)):
        (keys.kept if _contains(text, name) else keys.dropped).append(name)
    for value in before.values():
        (keys.kept if value in after.values() or _contains(text, value) else keys.dropped).append(
            value
        )
    if keys.dropped:
        reasons["rejected"].append(f"It drops a key point: {', '.join(keys.dropped[:3])}.")
    if keys.contradicted:
        reasons["rejected"].append(
            f"It contradicts a key point: {', '.join(keys.contradicted[:3])}."
        )

    # Meaning, negation and length.
    if edit.original.strip():
        if similarity is not None and similarity(edit.original, text) < MEANING_MIN:
            reasons["flagged"].append("Its meaning differs too much from the original.")
        if _flips_negation(original, text):
            reasons["flagged"].append(
                "It may say the opposite of the original (a \u201cnot\u201d changed)."
            )
        limit = max(LENGTH_FACTOR * len(original.split()), len(original.split()) + LENGTH_SLACK)
    else:
        limit = ADDITION_MAX_WORDS
    if len(text.split()) > limit:
        reasons["flagged"].append(f"It is too long ({len(text.split())} words).")

    verdict: Verdict = "accepted"
    for outcome in ("placeholder", "flagged", "rejected"):
        if reasons[outcome]:
            verdict = outcome
    ordered = reasons["rejected"] + reasons["flagged"] + reasons["placeholder"]
    return Result(verdict, text, list(dict.fromkeys(ordered)), keys)


def _same_value(claim: Claim, other: Claim) -> bool:
    """A key number kept in other words: the same value and kind, with its unit if both have
    one."""
    return (claim.kind, claim.currency, claim.value) == (
        other.kind,
        other.currency,
        other.value,
    ) and (not claim.unit or not other.unit or claim.unit == other.unit)


def _conflicts(claim: Claim, other: Claim) -> bool:
    """The same kind of fact with another value: "3 weeks" became "5 weeks"."""
    if (claim.kind, claim.currency) != (other.kind, other.currency) or claim.value == other.value:
        return False
    if claim.kind in ("currency", "percent", "year"):
        return True
    return bool(claim.unit) and claim.unit == other.unit


def _flips_negation(original: str, proposed: str) -> bool:
    """A sentence of the edit that says nearly the same as one of the original, with "not" added
    or removed."""
    for first in _sentences(original):
        words = _words(first)
        for second in _sentences(proposed):
            if len(words & _words(second)) >= 3 and _negated(first) != _negated(second):
                return True
    return False


def strongest(verdicts: Iterable[Verdict]) -> Verdict:
    return max(verdicts, key=_RANK.__getitem__, default="accepted")
