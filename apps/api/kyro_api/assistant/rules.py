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
    r"\b(?:promis\w*|guarant\w+|gaurant\w+)\b"
    r"|\bwill (?:i|we|it|this|that|kyro|my \w+)\b.{0,60}"
    r"\b(?:rank|customers?|clients?|traffic|visitors?|sales|revenue|income)\b",
    re.IGNORECASE | re.DOTALL,
)
_MONEY = re.compile(r"\b(?:refund\w*|money.?back|cancel\w*|invoice\w*)\b", re.IGNORECASE)
_PERSON = re.compile(
    r"\b(?:talk|speak|chat|connect me|transfer me|pass me|get me|contact)\b.{0,30}"
    r"\b(?:human|person|someone|somebody|agent|team|support|representative)\b"
    r"|\b(?:real|actual) (?:human|person)\b|\bhuman (?:help|support|agent)\b",
    re.IGNORECASE | re.DOTALL,
)
_NUMBER = re.compile(r"\d(?:[\d.,]*\d)?")
_FORECAST = re.compile(
    r"\b(?:will|going to|can expect to)\b[^.!?]{0,60}"
    r"\b(?:increase|improve|rise|grow|go up|boost|double|rank|attract|bring|earn|win)\b"
    r"|\b(?:caused|thanks to|because of|due to|as a result of) (?:your|the|this|that) "
    r"(?:change|fix|edit|page|rewrite|update)",
    re.IGNORECASE,
)
_NOT = re.compile(r"\b(?:no|not|never|cannot|nobody)\b|n['\u2019]t\b", re.IGNORECASE)
_LINK = re.compile(r"https?:|www\.|</?[a-z]|\[[^\]]*\]\(", re.IGNORECASE)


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


def refuse(answer: str, context: dict[str, Any]) -> str | None:
    """Why this answer is not shown, as a code for the log; None when it may be shown."""
    if not answer.strip():
        return "empty"
    if _LINK.search(answer):
        return "markup"
    promised = any(
        "guarant" in sentence.lower() and not _NOT.search(sentence)
        for sentence in re.split(r"[.!?]", answer)
    )
    if promised or _FORECAST.search(answer):
        return "forecast"
    # 95 and 100 belong to the scales: "a 95% band", "57 of 100".
    if _numbers(answer) - _numbers(_texts(context)) - {"95", "100"}:
        return "number"
    return None
