"""What the assistant says without a model, and what it never shows (BR-27, BR-33, D-120).

The model's text is only a proposal. An answer is shown when every number in it stands in the
owner's data and it neither promises nor claims a cause; otherwise the question goes to the team.
"""

import re
import unicodedata
from typing import Any

NO_PROMISE = (
    "No. Nobody can promise rankings, mentions, visitors or customers, and Kyro never does. Kyro "
    "shows what AI assistants answered, with how sure each number is, and Results compares pages "
    "you changed with similar pages you left alone."
)
_PROMISE = re.compile(
    r"\b(?:can|could|do|does|will|would) (?:you|kyro|anyone|anybody|someone)\b.{0,40}"
    r"\b(?:promise|g(?:ua|au)rantee?)\b"
    r"|\bpromise me\b|\bis (?:it|this|that) g(?:ua|au)ranteed\b"
    r"|\bwill (?:i|we|it|this|that|kyro|my \w+)\b.{0,60}"
    r"\b(?:rank|customers?|clients?|traffic|visitors?|sales|revenue|income)\b",
    re.IGNORECASE | re.DOTALL,
)
_MONEY = re.compile(r"\b(?:refund\w*|money.?back|cancel\w*|invoice\w*)\b", re.IGNORECASE)
_WHO = (
    r"(?:(?:a|an|the|your|some|real|actual|live|kyro) )*"
    r"(?:human|person|people|someone|somebody|agent|team|support|representative)\b"
)
_PERSON = re.compile(
    rf"\b(?:talk|speak|chat|connect me|transfer me|pass me) (?:to|with) {_WHO}"
    rf"|\b(?:contact|give me|get me|(?:help|answer|reply) from) {_WHO}"
    r"|\bhuman (?:help|support|agent)\b",
    re.IGNORECASE,
)

# What an answer may not say. Read clause by clause: "we cannot say whether it will rise" is honest.
_CLAUSE = re.compile(r"[.!?;,:\n\u2014]|\b(?:but|and|so|then)\b", re.IGNORECASE)
_NOT = re.compile(
    r"\b(?:no|not(?! only)|never|cannot|nobody|whether)\b|n['\u2019]t\b", re.IGNORECASE
)
_FUTURE = r"(?:\bwill\b|['\u2019]ll\b|\bgoing to\b|\bexpect\b|\bwould\b|\blikely\b|\bsoon\b)"
# The only things an answer may say about the future: where to look, and what Kyro does.
_SAFE_FUTURE = re.compile(
    r"(?:\bwill|['\u2019]ll) (?:then |also |only )?(?:find (?!you\b)|see\b|show\b|"
    r"tell\b|need\b|have to\b|measure\b|check\b|re-?check\b|re-?read\b|read\b|compare\b|count\b|"
    r"appear\b|be measured\b|be checked\b)",
    re.IGNORECASE,
)
_RESULT = r"\b(?:score|index|rankings?|mentions?|traffic|visibility|readiness|trend)\b"
_UP = r"(?:increas\w+|improv\w+|ris(?:e|es|ing)|grow\w*|go(?:es)? up|climb\w*|jump\w*|boost\w*)"
_MOVED = (
    r"\b(?:rose|raised|went (?:up|down)|increased|improved|climbed|grew|fell|dropped|jumped|"
    r"gained|lifted|boosted|lowered|pushed)\b"
)
_MORE = (
    r"\b(?:more|new|extra) (?:\w+ )?(?:customers?|clients?|patients?|buyers?|visitors?|visits|"
    r"traffic|sales|mentions?|income|revenue)\b"
)
_FORECAST = re.compile(
    rf"{_FUTURE}.*(?:\b(?:{_UP}|double|rank|attract|bring|earn|win|get named|be named|be cited|"
    rf"naming you)\b|{_MORE})"
    rf"|\b(?:should|could|can|may|might|helps?|brings?|gets?|means|expect)\b.*{_MORE}"
    rf"|\b(?:should|could|may|might|helps?)\b.*{_RESULT}.*\b{_UP}\b"
    rf"|{_RESULT} (?:\w+ )?(?:climbs|rises|grows|increases|improves|goes up)\b"
    r"|\bhelps? (?:you |your \w+ )?(?:\w+ )?(?:rank|win|attract)\b",
    re.IGNORECASE,
)
_CAUSE = re.compile(
    r"\b(?:caused?|led to|leads to|resulted in|results in|made your (?:score|index))\b"
    r"|\b(?:thanks to|because of|due to|as a result of) (?:your|the|this|that) (?:\w+ )?"
    r"(?:change|fix|edit|rewrite|update|summary|article)\b"
    rf"|{_MOVED}.*\b(?:because|due to|thanks to|as a result|since you|after you)\b"
    rf"|{_MOVED} (?:the|your) (?:\w+ )?{_RESULT}",
    re.IGNORECASE,
)
# Kyro never acts for the owner (CLAUDE.md Section 2).
_ACTED = re.compile(
    r"\b(?:i|we|kyro)(?: have| has|['\u2019]ve)? (?:(?!never\b|not\b)\w+ )?"
    r"(?:published|posted|sent|submitted|fixed|changed|updated|applied|contacted|emailed)\b",
    re.IGNORECASE,
)
_WORDS = re.compile(
    r"\b(?:doubled|tripled|quadrupled|halved|(?:twice|half) (?:as|the))\b"
    r"|\b(?:two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|twenty|thirty|fifty)"
    r"(?:[ -]\w+)? (?:points?|percent|times|%)",
    re.IGNORECASE,
)
_LINK = re.compile(r"https?:|www\.|</?[a-z]|\[[^\]]*\]\(", re.IGNORECASE)
_NUMBER = re.compile(r"\d(?:[\d.,]*\d)?")
# Digits that belong to a scale or a list and state no value.
_SCALE = re.compile(
    r"\b95 ?% (?:confidence|band)|\b(?:out )?of 100\b|/ ?100\b|^\s*\d{1,2}[.)] ",
    re.IGNORECASE | re.MULTILINE,
)
# The checks above read English, so an answer in another language is not shown yet (D-120).
_ROMAN_URDU = re.compile(
    r"\b(?:aap|apka|apki|apke|hai|hain|nahi|nahin|karein|karen|zaroor|liye|aur|kya|mein|wajah)\b",
    re.IGNORECASE,
)
# Kyro's own names that hold a word such as "win" or "Improve".
_NAMES = re.compile(
    r"\b(?:where they win|improve pages?|keyword improvement|rank (?:your )?(?:tasks|fixes))\b",
    re.IGNORECASE,
)


def asks_for_promise(question: str) -> bool:
    return bool(_PROMISE.search(question)) and not _MONEY.search(question)


def asks_for_person(question: str) -> bool:
    return bool(_PERSON.search(question))


def _numbers(text: str) -> set[str]:
    """Each number in one form: ASCII digits, no thousands separators, no closing zeros."""
    plain = "".join(
        str(unicodedata.digit(c)) if c.isdigit() and unicodedata.digit(c, None) is not None else c
        for c in text.replace("\u066b", ".").replace("\u066c", ",")
    )
    found = set()
    for match in _NUMBER.findall(plain):
        whole, _, rest = match.replace(",", "").partition(".")
        rest = rest.rstrip("0")
        found.add((whole.lstrip("0") or "0") + (f".{rest}" if rest else ""))
    return found


def _texts(value: Any) -> str:
    if isinstance(value, dict):
        return " ".join(f"{_texts(v)}" for v in value.values())
    if isinstance(value, list):
        return " ".join(_texts(v) for v in value)
    return str(value)


def _english(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    latin = sum("LATIN" in unicodedata.name(c, "") for c in letters)
    # A page title may be in another script; the answer itself may not.
    return 2 * latin >= len(letters) and len(_ROMAN_URDU.findall(text)) < 3


def _overclaims(answer: str) -> bool:
    for clause in _CLAUSE.split(_NAMES.sub("see", answer)):
        found = [
            m.start()
            for m in (
                _FORECAST.search(clause),
                _CAUSE.search(clause),
                _ACTED.search(clause),
                re.search(_FUTURE, _SAFE_FUTURE.sub("", clause), re.IGNORECASE),
            )
            if m
        ]
        at = clause.lower().find("guarant")
        if at >= 0:
            found.append(at)
        # Only a "not" that comes first makes the clause honest: "we cannot say whether it will
        # rise". "It will not rise" is a forecast too.
        if found and not _NOT.search(clause[: min(found)]):
            return True
    return False


def refuse(answer: str, context: dict[str, Any]) -> str | None:
    """Why this answer is not shown, as a code for the log; None when it may be shown."""
    if not answer.strip():
        return "empty"
    if _LINK.search(answer):
        return "markup"
    if not _english(answer):
        return "language"
    if _overclaims(answer):
        return "forecast"
    if _WORDS.search(answer) or _numbers(_SCALE.sub(" ", answer)) - _numbers(_texts(context)):
        return "number"
    return None
