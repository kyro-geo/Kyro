"""First questions for a new brand, made from what it offers and where (FR-2.2).

Written without the brand's name: they show whether an assistant names it unasked. Phase 3 replaces
them with questions made from the site itself.
"""

from dataclasses import dataclass

from kyro_api.text import contains, fold

COUNTRIES = {
    "PK": "Pakistan", "AE": "the United Arab Emirates", "GB": "the United Kingdom",
    "US": "the United States", "SA": "Saudi Arabia", "CA": "Canada", "AU": "Australia",
}  # fmt: skip

_TEMPLATES = (
    ("awareness", "What are the best {what}{place}?"),
    ("awareness", "Can you recommend {what}{place}?"),
    ("consideration", "Which {what}{place} have good reviews?"),
    ("consideration", "Which {what}{place} are the most trusted?"),
    ("decision", "Which {what}{place} are good and affordable?"),
    ("consideration", "How do I choose between {what}{place}?"),
    ("decision", "How much do {what}{place} charge?"),
    ("decision", "Which {what}{place} can help me quickly?"),
    ("awareness", "What are the top rated {what}{place} right now?"),
    ("consideration", "Which {what}{place} do people recommend, and why?"),
)


@dataclass(frozen=True)
class Suggestion:
    text: str
    stage: str


def suggest(category: str, city: str | None, country: str | None, limit: int) -> list[Suggestion]:
    place = city or COUNTRIES.get(country or "")
    where = f" in {place}" if place else ""
    return [
        Suggestion(text.format(what=category, place=where), stage)
        for stage, text in _TEMPLATES[:limit]
    ]


def normalized(text: str) -> str:
    """Two questions with the same result are the same question."""
    return fold(text) or text.strip()


def is_branded(text: str, names: list[str]) -> bool:
    return contains(text, names)
