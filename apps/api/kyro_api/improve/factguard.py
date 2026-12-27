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
from dataclasses import dataclass, field, replace
from functools import lru_cache
from typing import Literal
from uuid import UUID

from kyro_api.text import fold

GUARD_VERSION = "2026-12-10"
STAT = "[ADD VERIFIED STAT]"
QUOTE = "[ADD VERIFIED QUOTE]"
PLACEHOLDERS = (STAT, QUOTE)
# Design defaults, to calibrate on labelled edits (CLAUDE.md 3.5).
MEANING_MIN = 0.55  # Cosine similarity of the edit and the original.
LENGTH_FACTOR, LENGTH_SLACK = 2.0, 60  # An edit may be twice as long, plus 60 words.
ADDITION_MAX_WORDS = 180  # A new block (summary, FAQ answer) with no original.
# Words around a number that a source must share when units cannot be compared. A price already
# names its currency, so one shared word is enough there.
SHARED_WORDS = {"currency": 1, "percent": 2, "year": 1, "count": 2}
MAX_SENTENCES = 300  # Per text, for the negation check, which compares every pair.
# Bounds that keep hostile text cheap to check. Past them nothing more counts as support, so the
# guard only gets stricter: an edit with more numbers than any real passage is rejected.
MAX_CLAIMS = 1_000  # Read per source text.
MAX_EDIT_CLAIMS = 200  # Numbers, and separately quotations, in one edit.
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
          "bees": 20, "pachas": 50, "paanch": 5, "panch": 5, "chhe": 6, "saat": 7, "aath": 8,
          "gyarah": 11, "barah": 12, "pandrah": 15, "pachees": 25, "tees": 30, "chalees": 40,
          "sattar": 70, "assi": 80, "nabbay": 90, "nabbe": 90}  # fmt: skip
_MULTIPLIERS = {"hundred": 100, "sau": 100, "thousand": 1e3, "hazar": 1e3, "hazaar": 1e3,
                "lakh": 1e5, "lakhs": 1e5, "crore": 1e7, "crores": 1e7, "million": 1e6,
                "billion": 1e9}  # fmt: skip
_WORD = "|".join(sorted(_UNITS, key=len, reverse=True))
_MULTIPLIER = "|".join(sorted(_MULTIPLIERS, key=len, reverse=True))
_WORD_NUMBER = rf"\b(?:{_WORD})(?:[\s-]+(?:{_WORD}|{_MULTIPLIER}))*\b|\b(?:{_MULTIPLIER})\b"
_FRACTION = "[\u00bc-\u00be\u2150-\u215e]"
_NUMBER = re.compile(
    r"(?P<cur>(?:\b(?:rs\.?|pkr|usd|gbp|eur|aed)|[$\u00a3\u20ac])\s?)?"
    r"(?P<num>\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?(?:/\d+)?"
    rf"|{_FRACTION}|{_WORD_NUMBER})"
    r"(?P<pct>\s?(?:%|\bper\s?cent\b|\bpercent\b|\bfee?sad\b|\bfisad\b))?"
    r"(?P<scale>\s?(?:k|thousand|lakhs?|lac|million|m|crores?|billion|bn)\b)?"
    r"(?P<after>\s?(?:rupees|pkr)\b)?",
    re.IGNORECASE,
)
# "Thousands of clients", "millions in refunds": a quantity claim without a figure.
_VAGUE = re.compile(
    r"\b(?P<word>hundreds|thousands|millions|billions|lakhs|crores|dozens|decades?|fortnights?"
    r"|twice|couple(?=\s+of\b)|half(?=\s+(?:of|an?)\b))\b",
    re.IGNORECASE,
)
_VAGUE_VALUE = {"hundreds": 100, "thousands": 1e3, "millions": 1e6, "billions": 1e9,
                "lakhs": 1e5, "crores": 1e7, "dozens": 12, "decade": 10, "decades": 10,
                "fortnight": 14, "fortnights": 14, "twice": 2, "couple": 2,
                "half": 0.5}  # fmt: skip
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
# A price that is the lowest of a range: "from Rs 5,000", "Rs 5,000 onwards".
_FROM = re.compile(
    r"(?:from|starting|start(?:s|ing)? (?:at|from)|beginning at|as low as|as little as)\s*$", re.I
)
_ABOUT = re.compile(r"(?:about|around|nearly|almost|approximately|roughly|some)\s*$", re.I)
# After the number, and after its unit: "50+", "3 weeks or more".
_MORE_AFTER = re.compile(
    r"(?:\+|[\s-]*(?:[^\W\d_]+\s+)?(?:or more|or longer|and up|and above|plus|onwards|upwards)"
    r"\b)",
    re.I,
)
_LESS_AFTER = re.compile(r"[\s-]*(?:[^\W\d_]+\s+)?(?:or less|or fewer|or under)\b", re.I)
_RATE = re.compile(
    r"[\s-]*(?:[^\W\d_]+[\s-]+){0,2}?(?:per|every|each|a|an)\s+(?P<time>"
    + "|".join(sorted(_TIME))
    + r"|annum)s?\b"
    # Directly after the number or its unit: "Rs 5,000/month", "Rs 5,000 monthly", "p.a.".
    r"|(?:[\s-]*[^\W\d_]+)?\s*/\s*(?P<short>"
    + "|".join(sorted(_TIME))
    + r"|mo|mth|yr|wk|hr|annum)s?\b"
    r"|(?:[\s-]*[^\W\d_]+)?[\s-]+(?P<adverb>hourly|daily|nightly|weekly|monthly|yearly|annually)\b"
    r"|\s*p\.\s?a\.?(?!\w)",
    re.IGNORECASE,
)
# Frame words: what a price is for, how often and from what. Only words right beside a price
# count, so "Same-day returns for Rs 5,000" or "Rs 5,000 this year" carry no frame.
_PERIOD = {
    **dict.fromkeys(("month", "mahina", "mahine", "mahinay", "mo", "mth"), "month"),
    **dict.fromkeys(("year", "annum", "saal", "yr"), "year"),
    **dict.fromkeys(("quarter",), "quarter"),
    **dict.fromkeys(("week", "hafta", "haftay", "hafte", "wk", "fortnight"), "week"),
    **dict.fromkeys(("day", "din", "night"), "day"),
    **dict.fromkeys(("hour", "ghanta", "ghante", "hr", "minute"), "hour"),
}  # fmt: skip
_PERIODIC = {
    **dict.fromkeys(("monthly", "mahana", "pm"), "month"),
    **dict.fromkeys(("yearly", "annual", "annually", "salana", "pa"), "year"),
    "quarterly": "quarter", "weekly": "week", "fortnightly": "week", "daily": "day",
    "rozana": "day", "nightly": "day", "hourly": "hour",
}  # fmt: skip
_TAX = r"(?:tax|taxes|gst|vat|sales tax|all taxes)"
# Read on the folded words of a price's clause: `before` ends at the price, `after` starts at it.
_BEFORE_FRAME = [
    (re.compile(r"\b(?:from|starting(?: at| from)?|starts? (?:at|from)|begins?(?: at)?|"
                r"beginning at|as low as|as little as|minimum(?: of)?|min|at least)(?: a| an)?$"),
     "min"),
    (re.compile(r"\b(?:up to|upto|maximum(?: of)?|max|under|below|at most|less than|no more than)"
                r"(?: a| an)?$"), "max"),
    (re.compile(r"\b(?:about|around|approximately|approx|roughly|nearly|almost|estimated)$"),
     "about"),
    (re.compile(r"\b(?:kam az kam|kam se kam|at minimum)$"), "min"),
    (re.compile(r"\b(?:an? )?(?:extra|additional|further)$"), "excl"),
    (re.compile(r"\b(?:save|saves|saving|savings of|off|cashback of|cashback|refund of)$"),
     "deal"),
    (re.compile(r"\b(?:deposit|advance|down payment|installment|instalment|kist|discount"
                r"|discounted|sale|offer price)(?: of)?$"), "deal"),
]  # fmt: skip
_AFTER_FRAME = [
    (re.compile(r"^(?:onwards|upwards|and up|and above|or more|plus|se shuru|minimum|min)\b"),
     "min"),
    (re.compile(r"^(?:or less|max|maximum|tak|se kam)\b"), "max"),
    (re.compile(r"^(?:se zyada|se ziada|ya zyada|ya ziada|or above)\b"), "min"),
    (re.compile(r"^(?:\w+ )?(?:starting|base|minimum|opening|entry) (?:price|fee|rate)\b"
                r"|^starting\b|^to (?:start|begin)(?: with)?\b"), "min"),
    (re.compile(r"^(?:approx|approximately|roughly|or so|estimated)\b"), "about"),
    (re.compile(r"^excl\b"), "excl"),
    (re.compile(r"^(?:\w+ )?(?:non )?(?:refundable|cashback)\b"), "deal"),
    (re.compile(r"^(?:\w+ ){0,3}?(?:first|1st|opening|intro|introductory|trial|launch)\b"),
     "intro"),
    (re.compile(r"^(?:\w+ ){0,3}?new (?:client|customer|patient|student|member|user)s?\b"),
     "new"),
    (re.compile(r"^(?:\w+ )?(?:deposit|advance|down payment|installment|instalment|kist|off"
                r"|discount)\b|^after (?:a |the )?discount\b"), "deal"),
    (re.compile(rf"^(?:\w+ )?(?:excluding|exclusive of|excl|plus|\+|extra|not including) {_TAX}\b"
                rf"|^{_TAX} extra\b|^\+ ?{_TAX}\b"), "excl"),
    (re.compile(rf"^(?:\w+ )?(?:including|inclusive of|incl) {_TAX}\b|^all inclusive\b"),
     "incl"),
]  # fmt: skip
# "per return", "each visit", "per calendar month": what a price counts, right after it.
_AFTER_PER = re.compile(r"^(?:\w+ ){0,2}?(per|each|every|har|a|an)(?: calendar)? (\w+)")
_SLASH_PERIOD = re.compile(r"^\s*/\s*([^\W\d_]+)")
_RATE_WORD = {"annum": "year", "mo": "month", "mth": "month", "yr": "year", "wk": "week",
              "hr": "hour", "hourly": "hour", "daily": "day", "nightly": "night",
              "weekly": "week", "monthly": "month", "yearly": "year",
              "annually": "year"}  # fmt: skip

# Quotation marks, each with its closing mark. A straight single quote counts only when it is
# not an apostrophe inside a word.
_LINE = r"\n(?![ \t]*\n)"  # One line break; a blank line ends a quotation.


def _inside(closing: str, apostrophe: str = "") -> str:
    """The text of a quotation up to its closing mark, which it never holds (nor the opening
    marks of its kind, given in `closing` too). With `apostrophe`, that mark may also stand
    inside a word ("the team\u2019s work")."""
    inner = rf"[^{closing}\n]|{_LINE}"
    if apostrophe:
        inner += rf"|(?<=\w)[{apostrophe}](?=\w)"
    return rf"((?:{inner}){{1,2000}}+)"


_SINGLE = chr(0x2018) + chr(0x2019) + chr(0x201B) + chr(0x201A) + "'"
_DOUBLE = chr(0x201C) + chr(0x201D) + chr(0x201E) + chr(0x201F)
_QUOTE = re.compile(
    rf"(?<!\d)\"{_inside(chr(34))}\""
    rf"|[{_DOUBLE}]{_inside(_DOUBLE)}[\u201c\u201d\u201f]"
    rf"|(?<![\w'\u2019])[{_SINGLE}]{_inside(_SINGLE, chr(0x2019) + chr(39))}[\u2018\u2019'](?!\w)"
    rf"|\u00ab{_inside(chr(0xAB) + chr(0xBB))}\u00bb"
    rf"|\u2039{_inside(chr(0x2039) + chr(0x203A))}\u203a"
    rf"|\u300c{_inside(chr(0x300C) + chr(0x300D))}\u300d"
    rf"|\u300e{_inside(chr(0x300E) + chr(0x300F))}\u300f"
    rf"|\uff02{_inside(chr(0xFF02))}\uff02"
    rf"|\u2033{_inside(chr(0x2033))}\u2033"
    rf"|`{_inside('`')}`"
)
# An opening mark with no closing one: the rest of its paragraph is the quotation. A straight
# double mark after a digit is an inch mark, and a straight single one is too often an
# apostrophe to count.
_OPEN_QUOTE = re.compile(
    r"(?:(?<!\d)\"|[\u201c\u201e\u201f\u00ab\u300c\u300e\uff02\u2039\u201b\u201a]"
    r"|(?<![\w'\u2019])\u2018)((?:[^\n]|" + _LINE + r"){1,2000})"
)
# A bare domain: any top-level domain of 2 to 24 lower-case letters, except file extensions and
# abbreviations that look like one.
_NOT_TLD = (
    "js|ts|py|pdf|docx?|xlsx?|pptx?|jpe?g|png|gif|svg|webp|txt|csv|html?|php|aspx?|exe|"
    "zip|rar|mp3|mp4|json|xml|css|md|ie|eg|vs|etc|am|pm"
)
_URL = re.compile(
    r"\bhttps?://[^\s<>\"')]+|\bwww\.[^\s<>\"')]+"
    rf"|(?<![@\w.-])(?:[a-z0-9](?:[a-z0-9-]{{0,62}}[a-z0-9])?\.){{1,4}}"
    rf"(?-i:(?!(?:{_NOT_TLD})\b)[a-z]{{2,24}})"
    r"\b(?![.-]?\w)(?:/[^\s<>\"')]*)?",
    re.IGNORECASE,
)
_EMAIL = re.compile(r"[\w.+-]{1,64}@[\w-]{1,63}(?:\.[\w-]{1,63}){1,8}\b")
_PHONE = re.compile(r"(?<![\w])(?:\+\d{1,3}[\s-]?)?(?:\(?\d{2,5}\)?[\s-]?){2,4}\d{3,4}(?![\w])")
_NAME_WORD = r"(?:[A-Z][a-z'-]*[a-z](?:[A-Z][a-z]+)*|[A-Z]{2,}s?|[a-z][A-Z][A-Za-z]+)"
_ENTITY = re.compile(rf"\b{_NAME_WORD}(?:[ \t]+(?:&[ \t]+)?{_NAME_WORD})*")
_SENTENCE_END = re.compile(r"(?<=[.!?\u06d4\u061f])\s+|\n+")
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
    "based", "starting", "reach",
    "filing", "typically", "roughly", "nearly", "corporate", "personal",
    "business", "businesses", "small", "large", "almost", "approximately",
    "generally", "normally", "simply", "quick", "quickly", "affordable", "trusted", "experienced",
    "professional", "qualified", "certified", "registered", "licensed", "friendly", "reliable",
    "expert", "experts", "whatever", "whenever", "wherever", "instead", "besides", "beyond",
    "meanwhile", "otherwise", "therefore", "thus", "hence", "yearly", "weekly",
    "online", "offline", "walk", "drop", "share", "speak", "talk", "discuss", "submit", "fill",
    "sign", "register", "schedule", "arrange", "review", "prepare", "file", "filed", "tax",
    "taxes", "income", "salaried", "service", "services", "price", "pricing", "cost", "costs",
    "fee", "monthly", "patients", "students", "parents", "clients", "customers",
    "families", "companies", "teams", "staff", "doctors", "teachers", "classes", "lessons",
    "appointments", "consultations", "reports", "documents", "records", "questions", "answers",
    "needs", "looking", "unsure", "worried", "struggling", "tired",
}  # fmt: skip
# Ordinary words that open sentences of an article (D-142). Unlike the words above, one is skipped
# only when it stands alone: "Common mistakes" is no name, but "Common App" is checked whole.
_OPENERS = {
    "typical", "common", "past", "choosing", "comparing", "asking", "checking", "deciding",
    "hiring", "working", "getting", "having", "making", "using", "knowing", "understanding",
    "planning", "budgets", "timelines", "deadlines", "certifications", "qualifications",
    "experience", "communication", "different", "similar", "several", "various", "important",
    "useful", "helpful", "longer", "shorter", "larger", "smaller", "higher", "lower", "cheaper",
    "regular", "written", "previous", "recent", "depending", "according", "beware", "avoid",
    "consider", "decide", "define", "describe", "explain", "agree", "confirm", "remember",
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
    # Words leading to this price that no other price of its text has: "salaried" in "Salaried
    # returns cost Rs 5,000 and business returns Rs 8,000".
    distinct: frozenset[str] = frozenset()
    # Frame words of a price's clause, from the words before and after it: "month", "min",
    # "per:return". A price of an edit may not gain one its source lacks.
    frame: frozenset[str] = frozenset()
    # Content words within a few words of a price, in its sentence: "new", "client", "march" in
    # "For new clients, returns cost Rs 5,000 in March".
    window: frozenset[str] = frozenset()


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


def _bound(text: str, start: int, end: int, kind: str) -> str | None:
    before = text[max(0, start - 24) : start]
    after = text[end : end + 40]
    if _MORE.search(before) or _MORE_AFTER.match(after):
        return "more"
    if kind == "currency" and _FROM.search(before):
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
    word = fold(match.group("time") or match.group("short") or match.group("adverb") or "annum")
    word = _singular(word)
    return _RATE_WORD.get(word, word)


class _Spans:
    """Sorted, merged spans, to ask in log time whether a position falls inside one."""

    def __init__(self, spans: Iterable[tuple[int, int]]) -> None:
        merged: list[list[int]] = []
        for start, end in sorted(spans):
            if merged and start <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], end)
            else:
                merged.append([start, end])
        self.starts = [start for start, _ in merged]
        self.ends = [end for _, end in merged]

    def __contains__(self, position: int) -> bool:
        index = bisect.bisect_right(self.starts, position) - 1
        return index >= 0 and position < self.ends[index]


def claims(text: str) -> list[Claim]:
    """Numbers stated as facts. Digits inside a link, an email address or a phone number are
    not: those are protected elements, checked whole."""
    text = _digits(text)
    read = _Text(text)
    skip = _Spans((start, end) for _, _, start, end in _protected_spans(text))
    spans: list[tuple[int, int, Kind, float, str | None, str | None]] = []
    for match in _NUMBER.finditer(text):
        if match.start() in skip:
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
        if worded and kind == "count" and raw.lower() == "one":
            if not unit or (unit not in _TIME and not _plural_after(text, match.end())):
                continue  # "One client told us", "one of the best": "one" as an article.
        spans.append(
            (match.start(), match.end(), kind, value, _CURRENCY.get(currency) if currency else None,
             unit)
        )  # fmt: skip
    taken = _Spans((s, e) for s, e, *_ in spans)
    for match in _VAGUE.finditer(text):
        if match.start() in taken or match.start() in skip:
            continue
        word = match.group("word").lower()
        if len(spans) >= MAX_CLAIMS:
            break
        after = re.match(r"\s+of\b", text[match.end() :])
        unit = _unit_after(text, match.end() + (after.end() if after else 0))
        spans.append((match.start(), match.end(), "count", _VAGUE_VALUE[word], None, unit))
    spans.sort()
    found: list[Claim] = []
    previous_end = 0
    previous_price_end = 0  # D-107: the words of a sentence before a price, since the last one.
    sentence_words: dict[int, frozenset[str]] = {}
    kept = spans[:MAX_CLAIMS]
    for i, (start, end, kind, value, currency, unit) in enumerate(kept):
        begin, finish = read.sentence(start)
        if begin not in sentence_words:
            sentence_words[begin] = _words(text[begin:finish])
        before = text[max(begin, previous_end) : start]
        lead = _words(before)
        frame: frozenset[str] = frozenset()
        window: frozenset[str] = frozenset()
        if kind == "currency":
            following = kept[i + 1][0] if i + 1 < len(kept) else finish
            rest = text[end : max(end, min(finish, following))]
            frame = _frame(_clause_end(before), _clause_start(rest))
            # D-107: only for the first price of a sentence, so the words after one price can
            # never count for the next one ("Rs 3,000 for new patients plus Rs 2,000 for X-rays").
            if previous_price_end <= begin and start - begin <= WINDOW_CHARS:
                frame |= _fronted_frame(text[begin:start])
            previous_price_end = end
            # Text that runs into the next number is that number's clause: mark it with a digit.
            window = _window(text[begin:start], rest + (" 0" if following < finish else ""))
        found.append(
            Claim(
                kind, value, currency, unit, start, end, text[begin:finish], lead,
                sentence_words[begin], _bound(text, start, end, kind), _rate(text, end),
                frame=frame,
                window=window,
            )
        )  # fmt: skip
        previous_end = end
    return _with_distinct(found)


# Where a clause ends: a semicolon, a colon, a comma or a joining word.
_CLAUSE = re.compile(r"[;:,]|\b(?:and|but|or|while|whereas|so|which|that|aur|lekin)\b", re.I)
FRAME_WORDS = 4  # Words of a price's clause read on each side of it.


def _clause_end(before: str) -> str:
    """The end of the clause leading to a price: "a monthly fee of" in "2 to 4 days, and a
    monthly fee of"."""
    cuts = [m.end() for m in _CLAUSE.finditer(before)]
    return " ".join(before[cuts[-1] if cuts else 0 :].split()[-FRAME_WORDS:])


def _clause_start(after: str) -> str:
    """The start of the clause after a price, past the punctuation right after it: "billed
    monthly" in ", billed monthly, and filed in 3 days"."""
    after = after.lstrip(" ,-\u2013\u2014(")
    if after.startswith("/"):
        return after.split()[0] if after.split() else after
    cut = _CLAUSE.search(after)
    return " ".join(after[: cut.start() if cut else len(after)].split()[:FRAME_WORDS])


# D-107: a phrase at the start of a sentence, before a comma, that says what a price in the
# same clause is for: "For the first year, a business return costs Rs 8,000" puts "for the first
# year" where "Rs 8,000 for the first year" has it after the price. It is read as words after the
# price, so moving a qualifier to the front neither hides it nor counts as a new one.
_FRONTED = re.compile(
    r"^\s*((?:for|from|until|till|during|after|before|starting|excluding|including|per|each|"
    r"every|har|on|in|with|without)\b[^,;:]{0,60}),",
    re.IGNORECASE,
)


# Who and when a price is for, wherever it stands in the words before the price: "A first
# check-up for new patients costs Rs 2,000" and "For new patients, a first check-up is Rs 2,000"
# both say "first" and "new patients". Read the same way in sources and edits.
_QUALIFIERS = (
    (re.compile(r"\b(?:first|1st|opening|intro|introductory|trial|launch)\b"), "intro"),
    (re.compile(r"\bnew (?:client|customer|patient|student|member|user)s?\b"), "new"),
)


@lru_cache(maxsize=4096)
def _fronted_frame(segment: str) -> frozenset[str]:
    """Frame tokens from the words of a sentence before its first price, in the price's own
    clause: who or when the price is for anywhere in them ("A first check-up for new patients
    costs"), and a fronted phrase ("For the first year, ...") read as words after the price
    when the price is in the clause right after it."""
    cuts = [m.end() for m in _CLAUSE.finditer(segment)]
    clause = segment[cuts[-1] if cuts else 0 :]
    out: set[str] = {token for pattern, token in _QUALIFIERS if pattern.search(fold(clause))}
    match = _FRONTED.match(segment)
    if match and not _has_digit(match.group(1)) and not _CLAUSE.search(segment[match.end() :]):
        out |= _frame("", _clause_start(match.group(1)))
    return frozenset(out)


WINDOW_WORDS = 5  # Words read on each side of a price for the window check.
WINDOW_CHARS = 300  # Text read on each side before clauses are cut, so long inputs stay fast.
# Only quote marks end a window: a bracket, colon or "and" clause beside a price is part of it.
_WINDOW_STOP = re.compile(r"[\"\u201c\u201d\u00ab\u00bb]")
_OFFER_TALK = re.compile(
    r"\b(?:offer|price|deal|discount|rate|fee|only|until|till|ends?|ending|valid|expires?|new|"
    r"first|limited|this|that|these|those|until|before|after|from|book|booking|subject|if|when|"
    r"tak|sirf|sale|pay|paid|payment|charge|charged|charges|cost|costs|extra|tax|gst|more|less|"
    r"cheaper|rise|rises|increase|increases|double|doubles|upfront|advance|refund|refundable|"
    r"cover|covers|include|includes|included|late|alag|zyada|kam|stock|stocks|last|lasts|same|"
    r"too|also|likewise|as do|as does|as well)\b",
    re.IGNORECASE,
)
_CLAUSE_LINK = re.compile(
    r";|:(?!//)|,? \b(?:and|but|or|aur|lekin|whereas|while)\b|,", re.IGNORECASE
)


_NUMBER_TOKEN = re.compile(r"\S*\d\S*")


def _has_digit(text: str) -> bool:
    """A clause with a fact of its own: a number, a link or an email address."""
    return any(ch.isdigit() for ch in text) or "@" in text or bool(_URL.search(text))


def _window(before: str, after: str) -> frozenset[str]:
    """Content words of a price's clause, up to WINDOW_WORDS on each side, links and contacts
    left out."""
    cuts = [m.end() for m in _WINDOW_STOP.finditer(before)]
    before = before[cuts[-1] if cuts else 0 :]
    cut = _WINDOW_STOP.search(after)
    after = after[: cut.start() if cut else len(after)]
    before = " ".join(before[-WINDOW_CHARS:].split()[1:] if len(before) > WINDOW_CHARS
                      else before.split())  # fmt: skip
    after = after[:WINDOW_CHARS]
    # A clause that states a number of its own belongs to that number, not to this price.
    before_parts = _CLAUSE_LINK.split(before)
    kept = [before_parts.pop()]
    while before_parts and not _has_digit(before_parts[-1]):
        kept.insert(0, before_parts.pop())
    after_parts = _CLAUSE_LINK.split(after)
    links = [m.group(0) for m in _CLAUSE_LINK.finditer(after)]
    taken = [after_parts.pop(0)]
    while after_parts and not _has_digit(after_parts[0]):
        # An "and" clause after a price joins it only when it speaks of the price or a limit:
        # "and the offer ends in June" does, "and we file it fast" does not.
        if links.pop(0).strip() not in (";", ":") and not _OFFER_TALK.search(after_parts[0]):
            break
        taken.append(after_parts.pop(0))
    before, after = " ".join(kept), " ".join(taken)
    # Never past another number: its words are its own.
    before, after = _NUMBER_TOKEN.split(before)[-1], _NUMBER_TOKEN.split(after)[0]
    before = _URL.sub(" ", _EMAIL.sub(" ", before) if "@" in before else before)
    after = _URL.sub(" ", _EMAIL.sub(" ", after) if "@" in after else after)
    near = " ".join([*before.split()[-WINDOW_WORDS:], "|", *after.split()[:WINDOW_WORDS]])
    return _words(near)


# Words a reworded price sentence may always use: they say it is a price, not what it is for.
_PRICE_TALK = frozenset({
    "cost", "price", "priced", "pricing", "fee", "charge", "charged", "pay", "paid", "offer",
    "offered", "get", "getting", "file", "filed", "filing", "service", "package", "only", "just",
    "your", "you", "our", "we", "per", "each", "every", "rupee", "pkr", "kharcha", "qeemat",
    "fees", "hai", "hain", "amount", "total", "rate", "rates", "come", "comes", "cover", "covers",
    "take", "takes", "need", "needs", "people", "person", "everyone", "anyone", "require",
    "requires", "ask", "asks", "costs",
})  # fmt: skip


@lru_cache(maxsize=4096)
def _frame(before: str, after: str) -> frozenset[str]:
    """Frame tokens of a price from the words right before and right after it."""
    out: set[str] = set()
    slash = _SLASH_PERIOD.match(after)
    if slash:
        word = _singular(fold(slash.group(1)))
        out.add(_PERIOD.get(word) or {"annum": "year"}.get(word, f"per:{word}"))
    if re.match(rf"\s*\+\s*{_TAX}\b", after, re.IGNORECASE):
        out.add("excl")
    head = fold(before.replace("p.m.", " pm ").replace("p.a.", " pa "))
    tail = fold(after.replace("p.m.", " pm ").replace("p.a.", " pa "))
    for pattern, token in _BEFORE_FRAME:
        if pattern.search(head):
            out.add(token)
    for pattern, token in _AFTER_FRAME:
        if pattern.search(tail):
            out.add(token)
    # A period word as a rate: "monthly Rs 5,000", "har mahine Rs 5,000", "Rs 5,000 monthly",
    # "Rs 5,000, billed monthly", "Rs 5,000 per month".
    last = head.split()[-3:]
    for i, word in enumerate(last):
        if word in _PERIODIC:
            out.add(_PERIODIC[word])
        elif (
            _singular(word) in _PERIOD and i and last[i - 1] in ("per", "every", "each", "har", "a")
        ):
            out.add(_PERIOD[_singular(word)])
    for word in tail.split()[:3]:
        if word in _PERIODIC:
            out.add(_PERIODIC[word])
    per = _AFTER_PER.match(tail)
    if per:
        word = _singular(per.group(2))
        if word in _PERIOD:
            out.add(_PERIOD[word])
        elif per.group(1) not in ("a", "an"):  # "for a salaried return" counts nothing.
            out.add(f"per:{word}")
    return frozenset(out)


def _with_distinct(found: list[Claim]) -> list[Claim]:
    """Mark each price with the words that tell it apart from the other prices of its text."""
    prices: dict[str | None, list[int]] = {}
    for i, claim in enumerate(found):
        if claim.kind == "currency":
            prices.setdefault(claim.currency, []).append(i)
    for indexes in prices.values():
        if len(indexes) < 2:
            continue
        for i in indexes:
            others = [found[j].lead for j in indexes if j != i and found[j].value != found[i].value]
            if others:
                distinct = found[i].lead - frozenset().union(*others[:50])
                found[i] = replace(found[i], distinct=distinct)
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
    """A source states this claim. For a price, also:

    - with several prices in the source, it keeps a word only its own price has;
    - its clause gains no frame word ("per month", "from", "excluding tax").
    """
    return any(
        _same_claim(claim, other) and (claim.kind != "currency" or _price_placed(claim, other))
        for other in index.get(_key(claim), ())[:MAX_SAME_VALUE]
    )


def _window_changed(
    stated: list[Claim], source_claims: _Index, before: list[Claim], edited: str
) -> bool:
    """Words near a price in the edit that neither the source sentence nor the original has, or
    words near a price of the original that the edit drops."""
    edit_words = _words(edited)
    original_words = frozenset().union(*(c.words for c in before))
    for claim in stated:
        if claim.kind != "currency":
            continue
        matches = [
            o for o in source_claims.get(_key(claim), ())[:MAX_SAME_VALUE] if _same_frame(claim, o)
        ]
        new = claim.window - original_words - _PRICE_TALK
        if matches and all(new - o.words for o in matches):
            return True
    return any(c.kind == "currency" and c.window - edit_words - _PRICE_TALK for c in before)


def _same_price_frame(claim: Claim, other: Claim) -> bool:
    """Equal frames, where "per return" counts as kept when "return" leads either price ("A
    return costs Rs 5,000" restates "Rs 5,000 per return")."""
    leads = claim.lead | other.lead

    def kept(frame: frozenset[str]) -> frozenset[str]:
        return frozenset(t for t in frame if not (t.startswith("per:") and t[4:] in leads))

    return kept(claim.frame) == kept(other.frame)


_NONE: frozenset[str] = frozenset()


def _foreign_words(found: list[Claim]) -> dict[tuple[str | None, float], frozenset[str]]:
    """For each price value, the words a source gives only to prices of another value: on a page
    with "salaried returns cost Rs 5,000 and business returns cost Rs 8,000", "business" for Rs
    5,000. A price of an edit near such a word restates another service's price."""
    prices = [c for c in found if c.kind == "currency" and c.distinct][: MAX_SAME_VALUE * 4]
    own: dict[tuple[str | None, float], set[str]] = {}
    for c in prices:
        own.setdefault((c.currency, c.value), set()).update(c.distinct)
    return {
        key: frozenset().union(*(words for other, words in own.items()
                                 if other[0] == key[0] and other[1] != key[1])) - frozenset(mine)
        for key, mine in own.items()
    }  # fmt: skip


def _price_placed(claim: Claim, other: Claim) -> bool:
    """`claim` restates the price `other` with the same service and frame."""
    if not _same_price_frame(claim, other):
        return False
    return not other.distinct or bool((claim.lead | claim.window) & other.distinct)


# Names, quotations and protected elements -----------------------------------------------------


def _padded(text: str) -> str:
    return f" {fold(text)} "


def _contains(padded: Sequence[str], needle: str) -> bool:
    """`padded` are texts already folded by `_padded`, so a long source is folded once."""
    folded = fold(needle)
    return bool(folded) and any(f" {folded} " in text for text in padded)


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
        hyphened = "-" in first and first.split("-", 1)[1][:1].islower()  # "Low-cost", "Same-day"
        if starts and not rest and not first.isupper() and fold(first) in _OPENERS:
            continue
        if starts and (
            fold(first) in _STARTERS | _STOP or hyphened or not (strict or first.isupper())
        ):
            name = rest.strip(" '-&")
        if name and [w for w in fold(name).split() if w not in _COMMON]:
            out.append(name)
    return out


def _is_phone(found: str) -> bool:
    return len(re.sub(r"\D", "", found)) >= 7


def _protected_spans(text: str) -> list[tuple[str, str, int, int]]:
    """Links, email addresses and phone numbers in order, each with a key that ignores
    formatting. `text` has ASCII digits."""
    out = []
    for match in _URL.finditer(text):
        url = match.group(0).rstrip(".,;:!?")
        key = url.lower().removeprefix("https://").removeprefix("http://").removeprefix("www.")
        out.append(("url:" + key.rstrip("/"), url, match.start(), match.start() + len(url)))
    if "@" in text:
        for match in _EMAIL.finditer(text):
            out.append(("email:" + match.group(0).lower(), match.group(0), *match.span()))
    for match in _PHONE.finditer(text):
        if _is_phone(match.group(0)):
            key = "phone:" + re.sub(r"\D", "", match.group(0))[-10:]
            out.append((key, match.group(0).strip(), *match.span()))
    return sorted(out, key=lambda found: found[2])


def protected(text: str) -> dict[str, str]:
    """Links, email addresses and phone numbers, each by a key that ignores formatting."""
    return {key: value for key, value, _, _ in _protected_spans(_digits(text))}


def _contact_leads(text: str) -> dict[str, frozenset[str]]:
    """For each protected element, the words leading to it from the previous one or the sentence
    start: "Lahore office" in "Lahore office 0300 1234567, Karachi office 0321 7654321"."""
    read = _Text(text)
    out: dict[str, frozenset[str]] = {}
    previous = 0
    for key, _, start, end in _protected_spans(text)[:MAX_EDIT_CLAIMS]:
        begin, _ = read.sentence(start)
        out[key] = out.get(key, frozenset()) | _words(text[max(begin, previous) : start])
        previous = end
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
    """Quotations with their spans, then any opening mark left unclosed with the rest of its
    paragraph."""
    found = [
        (m.start(), m.end(), next(g for g in m.groups() if g is not None))
        for m in _QUOTE.finditer(text)
    ]
    taken = _Spans((start, end) for start, end, _ in found)
    position = 0
    while match := _OPEN_QUOTE.search(text, position):
        if match.start() in taken:
            position = match.start() + 1
            continue
        found.append((match.start(), match.end(), match.group(1)))
        position = match.end()
    return sorted(found)


# The check ------------------------------------------------------------------------------------


def validate(
    edit: Edit,
    sources: Sequence[Source],
    *,
    names: Iterable[str] = (),
    similarity: Callable[[str, str], float] | None = None,
    reframed: bool = False,
) -> Result:
    """Algorithm 6 for one edit. `sources` are the page and the live evidence; `names` are the
    brand's own names, which an edit may always use. `reframed` also flags a number the evidence
    states with other words beside it, which a placeholder alone would leave wrong (articles)."""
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
    folded_sources = [_padded(s) for s in source_texts]

    # Quotations first: only word for word from a source.
    text = proposed
    quoted = _quotations(text)
    if len(quoted) > MAX_EDIT_CLAIMS:
        return Result("rejected", "", ["It has more quotations than an edit can hold."], keys)
    missing = [
        (start, end)
        for start, end, inner in quoted
        if fold(inner) and not _contains(folded_sources, inner)
    ]
    for start, end in sorted(missing, reverse=True):
        text = text[:start] + QUOTE + text[end:]
    if missing:
        reasons["placeholder"].append(
            f"{len(missing)} quotation{'s' if len(missing) > 1 else ''} not found in your "
            "evidence replaced."
        )

    # Numbers: keep only claims that a source states; replace the others, last first.
    source_list = [c for s in source_texts for c in claims(s)]
    source_claims = _index(source_list)
    foreign = _foreign_words(source_list)
    shown = text
    stated = claims(text)
    if len(stated) > MAX_EDIT_CLAIMS:
        return Result("rejected", "", ["It has more numbers than an edit can hold."], keys)
    unsupported = [
        c for c in stated
        if not _supported(c, source_claims)
        or (c.kind == "currency"
            and c.window & foreign.get((c.currency, c.value), _NONE))
    ]  # fmt: skip
    for claim in sorted(unsupported, key=lambda c: -c.start):
        text = text[: claim.start] + STAT + text[claim.end :]
    if unsupported:
        reasons["placeholder"].append(
            f"{len(unsupported)} unsupported number{'s' if len(unsupported) > 1 else ''} "
            f"replaced: {', '.join(_describe(c, shown) for c in unsupported[:3])}."
        )
    keys.blocked = len(unsupported) + len(missing)
    # A number the evidence states, with other words beside it ("Rs 5,000 per month" for "Rs
    # 5,000 per return", "fewer than 1,200 clients"): the placeholder alone would leave the wrong
    # words for the owner to fill in, so it needs a look (and, in an article, is left out).
    # Same value and, when both have one, the same unit: "6 accountants" is not "6 days".
    if reframed and any(
        not c.unit or not o.unit or c.unit == o.unit
        for c in unsupported
        for o in source_claims.get(_key(c), ())
    ):
        reasons["flagged"].append(
            "It restates a number from your evidence with other words beside it: check what, "
            "who and when it is for."
        )

    # Names that nothing supports.
    known = [*folded_sources, *(_padded(n) for n in names)]
    new_names = [name for name in dict.fromkeys(entities(text)) if not _contains(known, name)]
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
    if any(_contacts_moved(s, text) for s in [original, *(s.text for s in sources)]):
        reasons["rejected"].append("It moves a link or contact detail to another place or office.")

    # Key points of the original.
    _key_points(original, claims(proposed)[:MAX_EDIT_CLAIMS], keys, reasons)
    edited = [_padded(text)]
    for name in dict.fromkeys(entities(original, strict=False)):
        (keys.kept if _contains(edited, name) else keys.dropped).append(name)
    for key, value in before.items():
        (keys.kept if key in after else keys.dropped).append(value)
    if keys.dropped:
        reasons["rejected"].append(f"It drops a key point: {', '.join(keys.dropped[:3])}.")
    if keys.contradicted:
        reasons["rejected"].append(
            f"It contradicts a key point: {', '.join(keys.contradicted[:3])}."
        )

    # Words beside a price: each must come from the sentence of the source price it restates, and
    # the original's must stay in the edit. No word list: "this month", "for new clients",
    # "payable in advance" and "while stocks last" all count.
    kept = [c for c in stated if c not in unsupported]
    if _window_changed(kept, source_claims, claims(original)[:MAX_EDIT_CLAIMS], text):
        reasons["flagged"].append(
            "It changes the words beside a price: check what, who and when the price is for."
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
            if (_same_claim(claim, o) or _same_value(claim, o)) and _same_price_frame(claim, o)
        ]
        grown = [
            o
            for o in by_value.get(_key(claim), ())[:MAX_SAME_VALUE]
            if _same_frame(claim, o) and not _same_price_frame(claim, o)
        ]
        placed = [o for o in same if not siblings or not distinct or (o.lead | o.window) & distinct]
        if placed:
            keys.kept.append(label)
        elif same or grown or any(_conflicts(claim, other) for other in after):
            keys.contradicted.append(label)
        else:
            keys.dropped.append(label)
        if claim.kind == "currency" and not placed:
            reasons["rejected"].append(f"It changes a price of the original ({label}).")


def _contacts_moved(source: str, proposed: str) -> bool:
    """With several contacts of one kind in `source`, each keeps its place in the edit: the
    Lahore number is led by "Lahore", never by "Karachi"."""
    before = _contact_leads(_digits(source))
    if len(before) < 2:
        return False
    after = _contact_leads(_digits(proposed))
    distinct: dict[str, frozenset[str]] = {}
    for key, lead in before.items():
        kind = key.split(":", 1)[0]
        others = [w for k, w in before.items() if k != key and k.startswith(kind + ":")]
        distinct[key] = lead - frozenset().union(*others[:50]) if others else frozenset()
    for key, lead in after.items():
        if key not in before:
            continue
        kind = key.split(":", 1)[0]
        theirs = frozenset().union(
            *(d for k, d in distinct.items() if k != key and k.startswith(kind + ":"))
        )
        if lead & theirs and not lead & distinct[key]:
            return True  # Led by another contact's words only.
    return False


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
