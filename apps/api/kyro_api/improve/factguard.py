"""The fact guard: edit validation (FR-4.2, FR-4.8, Algorithm 6, BR-25, D-014, D-060).

Every edit a model proposes is checked here before anyone sees it, and the code decides, not the
model. Allowed sources are the page being rewritten and the brand's live evidence.

- A quotation stays only when a source contains it word for word; otherwise it is replaced by
  `[ADD VERIFIED QUOTE]`. Quotations are checked first, so an invented quotation never survives
  with only its numbers hidden.
- A number (a price, a percentage, a year, a count or a duration, in digits, in words or as
  "thousands of") stays only when a source states the same claim: the same value, currency,
  unit, bound ("over", "up to") and rate ("per month"), or enough of the same words around it
  (D-014: "a number must match the same claim"). Otherwise it is replaced by `[ADD VERIFIED STAT]`
  and the edit becomes a placeholder.
- A name that no source and not the original contains flags the edit.
- A link, an email address, a phone number or a price of the original must stay, and an edit may
  not add one that no source has: either rejects the edit.
- Key points: every number, protected element and name of the original is kept, in its place when
  the original has several of a kind, or the edit is rejected (dropped or contradicted).
- A weak meaning match, a flipped negation, or an edit far longer than the original flags it.

Outcomes, strongest first: rejected, flagged, placeholder, accepted. An accepted edit never holds
a number or quotation that no source supports (NF-18).

Known limits, by design of a code guard: a name written in lower case is not recognised, and a
change of meaning without "not" ("free" becoming "paid") is caught only by the similarity check.
"""

import bisect
import re
import unicodedata
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Literal
from uuid import UUID

from kyro_api.text import fold

GUARD_VERSION = "2026-12-2"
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
MAX_SENTENCES = 300  # Per text, for the negation check, which compares every pair.
# Bounds that keep hostile text cheap to check. Past them nothing more counts as support, so the
# guard only gets stricter: an edit with more numbers than any real passage is rejected.
MAX_CLAIMS = 1_000  # Read per source text.
MAX_EDIT_CLAIMS = 200
MAX_SAME_VALUE = 50  # Source claims of one value compared with each claim of the edit.

Verdict = Literal["accepted", "placeholder", "flagged", "rejected"]
Kind = Literal["currency", "percent", "year", "count"]
_RANK: dict[Verdict, int] = {"accepted": 0, "placeholder": 1, "flagged": 2, "rejected": 3}

_CURRENCY = {"rs": "pkr", "rs.": "pkr", "pkr": "pkr", "rupees": "pkr", "$": "usd",
             "usd": "usd", "\u00a3": "gbp", "gbp": "gbp", "\u20ac": "eur", "eur": "eur",
             "aed": "aed"}  # fmt: skip
_SCALE = {"k": 1e3, "thousand": 1e3, "lakh": 1e5, "lac": 1e5, "lakhs": 1e5, "million": 1e6,
          "m": 1e6, "crore": 1e7, "crores": 1e7, "billion": 1e9, "bn": 1e9}  # fmt: skip
# Number words: English, and Roman Urdu words that are not also English words.
_UNITS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
          "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
          "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
          "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
          "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90, "dozen": 12, "das": 10,
          "bees": 20, "pachas": 50}  # fmt: skip
_MULTIPLIERS = {"hundred": 100, "sau": 100, "thousand": 1e3, "hazar": 1e3, "hazaar": 1e3,
                "lakh": 1e5, "lakhs": 1e5, "crore": 1e7, "crores": 1e7, "million": 1e6,
                "billion": 1e9}  # fmt: skip
_WORD = "|".join(sorted(_UNITS, key=len, reverse=True))
_MULTIPLIER = "|".join(sorted(_MULTIPLIERS, key=len, reverse=True))
_WORD_NUMBER = (
    rf"\b(?:{_WORD})(?:[\s-]+(?:{_WORD}|{_MULTIPLIER}))*\b|\b(?:{_MULTIPLIER})\b(?!\s+of\b)"
)
_FRACTION = "[\u00bc-\u00be\u2150-\u215e]"
_NUMBER = re.compile(
    r"(?P<cur>(?:\b(?:rs\.?|pkr|usd|gbp|eur|aed)|[$\u00a3\u20ac])\s?)?"
    r"(?P<num>\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?(?:/\d+)?"
    rf"|{_FRACTION}|{_WORD_NUMBER})"
    r"(?P<pct>\s?(?:%|\bper\s?cent\b|\bpercent\b))?"
    r"(?P<scale>\s?(?:k|thousand|lakhs?|lac|million|m|crores?|billion|bn)\b)?"
    r"(?P<after>\s?(?:rupees|pkr)\b)?",
    re.IGNORECASE,
)
# "Thousands of clients", "millions in refunds": a quantity claim without a figure.
_VAGUE = re.compile(
    r"\b(?P<word>hundreds|thousands|millions|billions|lakhs|crores|dozens)\b", re.IGNORECASE
)
_VAGUE_VALUE = {"hundreds": 100, "thousands": 1e3, "millions": 1e6, "billions": 1e9,
                "lakhs": 1e5, "crores": 1e7, "dozens": 12}  # fmt: skip
_TIME = {"second", "minute", "hour", "day", "week", "month", "year", "season", "semester",
         "term", "night", "time"}  # fmt: skip
_MORE = re.compile(
    r"(?:more than|over|above|at least|upwards of|in excess of|minimum of|min\.?)\s*$",
    re.IGNORECASE,
)
_LESS = re.compile(
    r"(?:fewer than|less than|under|below|up to|upto|at most|maximum of|max\.?|within)\s*$",
    re.IGNORECASE,
)
_ABOUT = re.compile(r"(?:about|around|nearly|almost|approximately|roughly|some)\s*$", re.I)
# After the number, and after its unit: "50+", "3 weeks or more".
_MORE_AFTER = re.compile(
    r"(?:\+|[\s-]*(?:[^\W\d_]+\s+)?(?:or more|or longer|and up|and above|plus)\b)", re.I
)
_LESS_AFTER = re.compile(r"[\s-]*(?:[^\W\d_]+\s+)?(?:or less|or fewer|or under)\b", re.I)
_RATE = re.compile(
    r"[\s-]*(?:[^\W\d_]+[\s-]+){0,2}?(?:per|every|each|a|an)\s+("
    + "|".join(sorted(_TIME))
    + r")s?\b",
    re.IGNORECASE,
)

# Quotation marks, each with its closing mark. A straight single quote counts only when it is
# not an apostrophe inside a word.
_QUOTE = re.compile(
    r"\"([^\"\n]{1,2000})\""
    r"|\u201c([^\u201d\n]{1,2000})\u201d"
    r"|\u201e([^\u201c\u201d\n]{1,2000})[\u201c\u201d]"
    r"|\u2018([^\u2019\n]{1,2000})\u2019(?!\w)"
    r"|\u00ab([^\u00bb\n]{1,2000})\u00bb"
    r"|\u2039([^\u203a\n]{1,2000})\u203a"
    r"|\u300c([^\u300d\n]{1,2000})\u300d"
    r"|(?<![\w'])'([^'\n]{1,2000})'(?![\w'])"
)
_URL = re.compile(r"\bhttps?://[^\s<>\"')]+|\bwww\.[^\s<>\"')]+", re.IGNORECASE)
_EMAIL = re.compile(r"[\w.+-]{1,64}@[\w-]{1,63}(?:\.[\w-]{1,63}){1,8}\b")
_PHONE = re.compile(r"(?<![\w])(?:\+\d{1,3}[\s-]?)?(?:\(?\d{2,5}\)?[\s-]?){2,4}\d{3,4}(?![\w])")
_NAME_WORD = r"(?:[A-Z][a-z'-]*[a-z](?:[A-Z][a-z]+)*|[A-Z]{2,}s?|[a-z][A-Z][A-Za-z]+)"
_ENTITY = re.compile(rf"\b{_NAME_WORD}(?:[ \t]+(?:&[ \t]+)?{_NAME_WORD})*")
_SENTENCE_END = re.compile(r"(?<=[.!?:\u06d4\u061f])\s+|\n+")
_SENTENCE_START = ".!?:\n\u06d4\u061f\"\u201c\u201e\u2018'\u00ab([]"
_NEGATION = {"not", "no", "never", "without", "cannot", "dont", "doesnt", "isnt", "arent",
             "wont", "nahi", "nahin", "na"}  # fmt: skip
_STOP = {"the", "and", "for", "with", "from", "that", "this", "our", "your", "you", "are", "was",
         "were", "has", "have", "will", "can", "all", "any", "per", "each", "into", "more",
         "than", "its", "their", "they", "them", "who", "what", "when", "how", "about", "over",
         "also", "only", "just", "most", "very", "out", "not", "but", "may", "after", "before",
         "within", "upto", "least", "start", "starts", "takes", "take", "around", "ke",
         "ki", "ka", "aur", "hai", "hain", "se", "mein", "ko", "of", "in", "on", "to", "at", "by",
         "or", "an", "is", "be", "as", "it", "so", "if", "a"}  # fmt: skip
# Capitalized words that are never names on their own.
_COMMON = {"monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
           "january", "february", "march", "april", "may", "june", "july", "august",
           "september", "october", "november", "december", "faq", "faqs", "i", "q", "a", "we",
           "our", "you", "your", "the", "add", "verified", "stat", "quote", "it", "this", "if",
           "yes", "no", "ai", "am", "pm", "ltd", "pvt", "inc", "co", "rs", "pkr", "usd", "gbp",
           "eur", "aed", "mr", "mrs", "ms", "dr", "sir", "madam"}  # fmt: skip
# Words that often start a sentence. Any other capitalized word at a sentence start is read as a
# possible name, so an invented "Forbes ranks us first." is still checked.
_STARTERS = {
    "a", "about", "after", "again", "all", "also", "although", "always", "an", "and", "another",
    "any", "anyone", "apply", "are", "as", "ask", "at", "available", "be", "because", "before",
    "being", "best", "book", "both", "bring", "but", "by", "call", "can", "check", "choose",
    "clear", "come", "compare", "contact", "could", "current", "daily", "do", "does", "don't",
    "during", "each", "early", "easy", "either", "email", "even", "every", "everyone",
    "everything", "expect", "fast", "fees", "few", "files", "find", "first", "follow", "for",
    "free", "from", "full", "get", "give", "go", "good", "great", "had", "has", "have", "he",
    "help", "her", "here", "his", "home", "how", "however", "if", "in", "including", "is", "it",
    "its", "join", "just", "keep", "know", "last", "learn", "let", "like", "local", "look",
    "make", "many", "message", "more", "most", "much", "must", "my", "need", "never", "new",
    "next", "no", "not", "now", "of", "often", "on", "once", "one", "only", "open", "or",
    "order", "other", "others", "our", "ours", "over", "pay", "plan", "please", "plus",
    "prices", "read", "ready", "request", "result", "results", "returns", "same", "save", "see",
    "send", "she",
    "should", "simple", "since", "so", "some", "start", "still", "such", "take", "tell", "than",
    "thanks", "that", "the", "their", "then", "there", "these", "they", "this", "those",
    "through", "to", "today", "too", "try", "two", "under", "unlike", "until", "upload", "us",
    "use", "usually", "visit", "want", "was", "we", "well", "were", "what", "when", "where",
    "whether", "which", "while", "who", "why", "will", "with", "within", "without", "would",
    "write", "yes", "yet", "you", "your", "aap", "agar", "bas", "hamara", "hamare", "hamari",
    "hum", "kaise", "kitna", "kya", "mazeed", "rabta", "sirf", "woh", "yeh",
}  # fmt: skip


@dataclass(frozen=True)
class Source:
    """A text that generated content may rely on: the page, or one evidence item."""

    text: str
    evidence_id: UUID | None = None


@dataclass(frozen=True)
class Claim:
    kind: Kind
    value: float
    currency: str | None
    unit: str | None  # The word after the number, folded and singular, if it is a word.
    start: int
    end: int
    sentence: str
    lead: frozenset[str] = frozenset()  # Words between the last number or sentence start and this.
    words: frozenset[str] = frozenset()  # Words of the sentence.
    bound: str | None = None  # "more", "less" or "about".
    rate: str | None = None  # "month" in "Rs 5,000 per month": a time word only.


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


def _word_value(phrase: str) -> float:
    total, current = 0.0, 0.0
    for word in re.split(r"[\s-]+", phrase.lower()):
        if word in _UNITS:
            current += _UNITS[word]
        elif word in ("hundred", "sau"):
            current = (current or 1) * 100
        elif word in _MULTIPLIERS:
            total += (current or 1) * _MULTIPLIERS[word]
            current = 0
    return total + current


def _value(raw: str) -> float:
    raw = raw.lower().replace(",", "")
    if len(raw) == 1 and not raw.isascii():
        return float(unicodedata.numeric(raw))
    if "/" in raw:
        top, bottom = raw.split("/")
        return float(top) / float(bottom) if float(bottom) else float(top)
    if raw[0].isdigit():
        return float(raw)
    return _word_value(raw)


class _Text:
    """One text with its sentence boundaries, read once."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.ends = [(m.start(), m.end()) for m in _SENTENCE_END.finditer(text)]
        self._starts = [end for _, end in self.ends]

    def sentence(self, position: int) -> tuple[int, int]:
        index = bisect.bisect_right(self._starts, position)
        begin = self._starts[index - 1] if index else 0
        end = self.ends[index][0] if index < len(self.ends) else len(self.text)
        return begin, end


def _bound(text: str, start: int, end: int) -> str | None:
    before = text[max(0, start - 24) : start]
    after = text[end : end + 40]
    if _MORE.search(before) or _MORE_AFTER.match(after):
        return "more"
    if _LESS.search(before) or _LESS_AFTER.match(after):
        return "less"
    if _ABOUT.search(before):
        return "about"
    return None


def _rate(text: str, end: int) -> str | None:
    match = _RATE.match(text[end : end + 60])
    if not match:
        return None
    return _singular(fold(match.group(1)))


def claims(text: str) -> list[Claim]:
    """Numbers stated as facts. Digits inside a link, an email address or a phone number are
    not: those are protected elements, checked whole."""
    text = _digits(text)
    read = _Text(text)
    skip = [m.span() for m in _URL.finditer(text)]
    if "@" in text:
        skip += [m.span() for m in _EMAIL.finditer(text)]
    skip += [m.span() for m in _PHONE.finditer(text) if _is_phone(m.group(0))]
    spans: list[tuple[int, int, Kind, float, str | None, str | None]] = []
    for match in _NUMBER.finditer(text):
        if any(start <= match.start() < end for start, end in skip):
            continue
        raw = match.group("num")
        value = _value(raw)
        scale = (match.group("scale") or "").strip().lower()
        currency = (match.group("cur") or "").strip().lower() or (
            match.group("after") or ""
        ).strip().lower()
        if scale == "m" and not currency:
            continue  # "5 m" is more often metres than millions.
        value *= _SCALE.get(scale, 1)
        worded = not raw[0].isdigit() and raw.isascii()
        unit = _unit_after(text, match.end())
        kind: Kind
        if match.group("pct"):
            kind = "percent"
        elif currency:
            kind = "currency"
        elif raw.isdigit() and len(raw) == 4 and 1900 <= value <= 2099:
            kind = "year"
        else:
            kind = "count"
        if worded and kind == "count":
            if not unit:
                continue  # "one of the best" is not a claim; "three weeks" is.
            if raw.lower() == "one" and unit not in _TIME and not _plural_after(text, match.end()):
                continue  # "One client told us" uses "one" as an article.
        spans.append(
            (match.start(), match.end(), kind, value, _CURRENCY.get(currency) if currency else None,
             unit)
        )  # fmt: skip
    for match in _VAGUE.finditer(text):
        if any(s <= match.start() < e for s, e, *_ in spans) or any(
            s <= match.start() < e for s, e in skip
        ):
            continue
        word = match.group("word").lower()
        after = re.match(r"\s+of\b", text[match.end() :])
        unit = _unit_after(text, match.end() + (after.end() if after else 0))
        spans.append((match.start(), match.end(), "count", _VAGUE_VALUE[word], None, unit))
    spans.sort()
    found = []
    previous_end = 0
    sentence_words: dict[int, frozenset[str]] = {}
    for start, end, kind, value, currency, unit in spans[:MAX_CLAIMS]:
        begin, finish = read.sentence(start)
        if begin not in sentence_words:
            sentence_words[begin] = _words(text[begin:finish])
        lead = _words(text[max(begin, previous_end) : start])
        found.append(
            Claim(
                kind, value, currency, unit, start, end, text[begin:finish], lead,
                sentence_words[begin], _bound(text, start, end), _rate(text, end),
            )
        )  # fmt: skip
        previous_end = end
    return found


def _unit_after(text: str, end: int) -> str | None:
    word = re.match(r"[\s-]*([^\W\d_]+)", text[end : end + 60])
    if not word:
        return None
    folded = _singular(fold(word.group(1)))
    return None if not folded or folded in _STOP else folded


def _plural_after(text: str, end: int) -> bool:
    word = re.match(r"[\s-]*([^\W\d_]+)", text[end : end + 60])
    return word is not None and fold(word.group(1)).endswith("s")


@lru_cache(maxsize=4096)
def _words(text: str) -> frozenset[str]:
    return frozenset(
        _singular(w)
        for w in fold(_digits(text)).split()
        if len(w) >= 3 and w not in _STOP and not w.isdigit()
    )


def _equal(a: float, b: float) -> bool:
    return abs(a - b) <= 1e-9 * max(1.0, abs(a))


def _same_frame(claim: Claim, other: Claim) -> bool:
    return (claim.kind, claim.currency, claim.bound, claim.rate) == (
        other.kind,
        other.currency,
        other.bound,
        other.rate,
    ) and _equal(claim.value, other.value)


def _same_claim(claim: Claim, other: Claim) -> bool:
    if not _same_frame(claim, other):
        return False
    if claim.unit and other.unit:
        return claim.unit == other.unit
    shared = (claim.words & other.words) - {claim.unit, other.unit}
    return len(shared) >= SHARED_WORDS[claim.kind]


_Index = dict[tuple[str, str | None, float], list[Claim]]


def _index(found: Iterable[Claim]) -> _Index:
    """Claims by kind, currency and value, so a long page is compared in linear time."""
    out: _Index = {}
    for claim in found:
        out.setdefault(_key(claim), []).append(claim)
    return out


def _key(claim: Claim) -> tuple[str, str | None, float]:
    return claim.kind, claim.currency, round(claim.value, 6)


def _supported(claim: Claim, index: _Index) -> bool:
    return any(_same_claim(claim, other) for other in index.get(_key(claim), ())[:MAX_SAME_VALUE])


# Names, quotations and protected elements -----------------------------------------------------


def _contains(haystack: str, needle: str) -> bool:
    folded = fold(needle)
    return bool(folded) and f" {folded} " in f" {fold(haystack)} "


def entities(text: str, *, strict: bool = True) -> list[str]:
    """Capitalized names and acronyms. At a sentence start, a common word is not a name; with
    `strict` false, no single word there is, so ordinary words of the original are not key
    points."""
    out = []
    for match in _ENTITY.finditer(text):
        name = match.group(0).strip(" '-&")
        before = text[: match.start()].rstrip()
        first, _, rest = name.partition(" ")
        starts = not before or before[-1] in _SENTENCE_START
        if starts and (fold(first) in _STARTERS | _STOP or not (strict or first.isupper())):
            name = rest.strip(" '-&")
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
    if "@" in text:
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
    return [s for s in _SENTENCE_END.split(text) if s.strip()][:MAX_SENTENCES]


def _describe(claim: Claim, text: str) -> str:
    """`text` is the one the claim was read from, digits already made ASCII."""
    unit = re.match(r"[\s-]*[^\W\d_]+", text[claim.end :]) if claim.unit else None
    return text[claim.start : claim.end + (unit.end() if unit else 0)].strip()


def _quotations(text: str) -> list[tuple[int, int, str]]:
    return [
        (m.start(), m.end(), next(g for g in m.groups() if g is not None))
        for m in _QUOTE.finditer(text)
    ]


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

    if not fold(proposed) and not any(p in proposed for p in PLACEHOLDERS):
        return Result("rejected", "", ["The edit is empty."], keys)
    unknown_refs = [ref for ref in edit.evidence_refs if ref not in allowed_ids]
    if unknown_refs:
        reasons["rejected"].append("It cites evidence that is not in your evidence list.")
    if any(p in proposed for p in PLACEHOLDERS):
        reasons["placeholder"].append("It leaves a fact for you to add.")

    source_texts = [s.text for s in sources] + [edit.original]

    # Quotations first: only word for word from a source.
    text = proposed
    missing = [
        (start, end)
        for start, end, inner in _quotations(text)
        if fold(inner) and not any(_contains(s, inner) for s in source_texts)
    ]
    for start, end in sorted(missing, reverse=True):
        text = text[:start] + QUOTE + text[end:]
    if missing:
        reasons["placeholder"].append(
            f"{len(missing)} quotation{'s' if len(missing) > 1 else ''} not found in your "
            "evidence replaced."
        )

    # Numbers: keep only claims that a source states; replace the others, last first.
    source_claims = _index(c for s in source_texts for c in claims(s))
    shown = text
    stated = claims(text)
    if len(stated) > MAX_EDIT_CLAIMS:
        return Result("rejected", "", ["It has more numbers than an edit can hold."], keys)
    unsupported = [c for c in stated if not _supported(c, source_claims)]
    for claim in sorted(unsupported, key=lambda c: -c.start):
        text = text[: claim.start] + STAT + text[claim.end :]
    if unsupported:
        reasons["placeholder"].append(
            f"{len(unsupported)} unsupported number{'s' if len(unsupported) > 1 else ''} "
            f"replaced: {', '.join(_describe(c, shown) for c in unsupported[:3])}."
        )
    keys.blocked = len(unsupported) + len(missing)

    # Names that nothing supports.
    known = [*source_texts, *names]
    new_names = [
        name for name in dict.fromkeys(entities(text)) if not any(_contains(k, name) for k in known)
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
    _key_points(original, claims(proposed)[:MAX_EDIT_CLAIMS], keys, reasons)
    for name in dict.fromkeys(entities(original, strict=False)):
        (keys.kept if _contains(text, name) else keys.dropped).append(name)
    for key, value in before.items():
        (keys.kept if key in after else keys.dropped).append(value)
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


def _key_points(
    original: str, after: list[Claim], keys: KeyPoints, reasons: dict[Verdict, list[str]]
) -> None:
    """Each number of the original is kept with the same frame, unit and, when the original has
    several of its kind, the same words leading to it: two swapped prices are a contradiction."""
    found = claims(original)
    by_value = _index(after)
    kinds: dict[tuple[str, str | None], list[Claim]] = {}
    for claim in found:
        kinds.setdefault((claim.kind, claim.currency), []).append(claim)
    for claim in found:
        label = _describe(claim, original)
        siblings = [c for c in kinds[(claim.kind, claim.currency)] if c is not claim][
            :50
        ]  # Enough to tell two prices of one passage apart.
        distinct = claim.lead - frozenset().union(*(c.lead for c in siblings))
        same = [
            o
            for o in by_value.get(_key(claim), ())[:MAX_SAME_VALUE]
            if _same_claim(claim, o) or _same_value(claim, o)
        ]
        placed = [o for o in same if not siblings or not distinct or o.lead & distinct]
        if placed:
            keys.kept.append(label)
        elif same or any(_conflicts(claim, other) for other in after):
            keys.contradicted.append(label)
        else:
            keys.dropped.append(label)
        if claim.kind == "currency" and not placed:
            reasons["rejected"].append(f"It changes a price of the original ({label}).")


def _same_value(claim: Claim, other: Claim) -> bool:
    """A key number kept in other words: the same value, kind and frame, with its unit if both
    have one."""
    return _same_frame(claim, other) and (
        not claim.unit or not other.unit or claim.unit == other.unit
    )


def _conflicts(claim: Claim, other: Claim) -> bool:
    """The same kind of fact with another value or frame: "3 weeks" became "5 weeks", "Rs 5,000"
    became "Rs 5,000 per month"."""
    if (claim.kind, claim.currency) != (other.kind, other.currency) or _same_frame(claim, other):
        return False
    if claim.kind in ("currency", "percent", "year"):
        return True
    return bool(claim.unit) and claim.unit == other.unit


def _flips_negation(original: str, proposed: str) -> bool:
    """A sentence of the edit that says nearly the same as one of the original, with "not" added
    or removed."""
    second_sentences = [(_words(s), _negated(s)) for s in _sentences(proposed)]
    for first in _sentences(original):
        words, negated = _words(first), _negated(first)
        for other, other_negated in second_sentences:
            if negated != other_negated and len(words & other) >= 3:
                return True
    return False


def strongest(verdicts: Iterable[Verdict]) -> Verdict:
    return max(verdicts, key=_RANK.__getitem__, default="accepted")
