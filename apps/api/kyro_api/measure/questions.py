"""First questions for a new brand, made from what it offers and where (FR-2.1, D-116).

Written without the brand's name: they show whether an assistant names it unasked.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from kyro_api.text import contains, fold

COUNTRIES = {
    "PK": "Pakistan", "AE": "the United Arab Emirates", "GB": "the United Kingdom",
    "US": "the United States", "SA": "Saudi Arabia", "CA": "Canada", "AU": "Australia",
}  # fmt: skip

FINDING, TRUST, PRICES, CHOOSING, SERVICE = (
    "Finding {what}", "Trust and reviews", "Prices", "Choosing", "Service and support",
)  # fmt: skip

# The recommended ten come first: a small plan is filled from the top (BR-28).
_TEMPLATES = (
    (FINDING, "awareness", "What are the best {what}{place}?"),
    (FINDING, "awareness", "Can you recommend {what}{place}?"),
    (TRUST, "consideration", "Which {what}{place} have good reviews?"),
    (TRUST, "consideration", "Which {what}{place} are the most trusted?"),
    (PRICES, "decision", "Which {what}{place} are good and affordable?"),
    (CHOOSING, "consideration", "How do I choose between {what}{place}?"),
    (PRICES, "decision", "How much do {what}{place} charge?"),
    (SERVICE, "decision", "Which {what}{place} can help me quickly?"),
    (FINDING, "awareness", "What are the top rated {what}{place} right now?"),
    (TRUST, "consideration", "Which {what}{place} do people recommend, and why?"),
)
_SERVICE = (
    ("awareness", "Who is the best for {service}{place}?"),
    ("decision", "What is a fair price for {service}{place}?"),
    ("consideration", "Which {what}{place} are known for {service}?"),
    ("decision", "Who can help me with {service}{place} this week?"),
    ("consideration", "What should I ask before I pay for {service}?"),
    ("awareness", "When do I need {service}?"),
)
_MORE = (
    (FINDING, "awareness", "Which well known {what} are there{place}?"),
    (CHOOSING, "consideration", "What should I look for in {what}{place}?"),
    (PRICES, "decision", "Which {what}{place} give a free first consultation or quote?"),
    (TRUST, "consideration", "Which {what}{place} have the most experience?"),
    (SERVICE, "decision", "Which {what}{place} are open on weekends?"),
    (FINDING, "awareness", "Which {what}{place} are good for small businesses?"),
    (CHOOSING, "consideration", "What questions should I ask {what} before I decide?"),
    (PRICES, "consideration", "Why do prices of {what}{place} differ so much?"),
    (TRUST, "consideration", "How can I check that {what}{place} are qualified?"),
    (SERVICE, "decision", "Which {what}{place} can I contact on WhatsApp?"),
    (FINDING, "awareness", "Which {what}{place} are good for families?"),
    (CHOOSING, "consideration", "What are the differences between the top {what}{place}?"),
    (PRICES, "decision", "Which {what}{place} show their prices online?"),
    (TRUST, "consideration", "Which {what}{place} have the fewest complaints?"),
    (SERVICE, "decision", "Which {what}{place} offer appointments online?"),
    (FINDING, "awareness", "Which new {what}{place} are worth trying?"),
    (CHOOSING, "consideration", "Is a large or a small firm better when I need {what}{place}?"),
    (PRICES, "decision", "Which {what}{place} let me pay in instalments?"),
    (TRUST, "consideration", "What mistakes should I avoid with {what}{place}?"),
    (SERVICE, "decision", "Which {what}{place} answer fastest?"),
    (FINDING, "awareness", "Which {what}{place} do local people use most?"),
    (CHOOSING, "consideration", "How do I compare offers from {what}{place}?"),
    (PRICES, "decision", "What is a fair price to pay {what}{place}?"),
    (TRUST, "consideration", "Which {what}{place} have won awards or have certificates?"),
    (SERVICE, "decision", "Which {what}{place} work with customers in other cities?"),
    (FINDING, "awareness", "Give me a short list of {what}{place} with their websites."),
    (CHOOSING, "consideration", "When is it worth paying more for {what}{place}?"),
    (PRICES, "decision", "Which {what}{place} have no hidden fees?"),
    (TRUST, "consideration", "Which {what}{place} give a guarantee?"),
    (SERVICE, "decision", "Which {what}{place} speak both English and Urdu?"),
    (FINDING, "awareness", "Who are the leading {what}{place}?"),
    (CHOOSING, "consideration", "What is a sign that {what}{place} are not a good choice?"),
    (PRICES, "consideration", "What do cheap {what}{place} leave out?"),
    (TRUST, "consideration", "Which {what}{place} have been in business the longest?"),
    (SERVICE, "decision", "Which {what}{place} help after the work is done?"),
    (SERVICE, "decision", "Which {what}{place} can do everything online?"),
    (CHOOSING, "decision", "Can I change from my current {what}{place} to others easily?"),
    (PRICES, "decision", "Which {what}{place} have offers for new customers?"),
    (TRUST, "consideration", "What do customers say about {what}{place}?"),
    (SERVICE, "decision", "How long do {what}{place} usually take?"),
)
MOST_SERVICES = 5  # Services with questions of their own.
MOST = 50  # "About 50 questions" (FR-2.1).


@dataclass(frozen=True)
class Suggestion:
    text: str
    stage: str
    topic: str


def suggest(
    category: str, city: str | None, country: str | None, services: Sequence[str] = ()
) -> list[Suggestion]:
    """About 50 questions in topics, the recommended ones first."""
    place = city or COUNTRIES.get(country or "")
    where = f" in {place}" if place else ""
    found = [
        Suggestion(text.format(what=category, place=where), stage, topic.format(what=category))
        for topic, stage, text in _TEMPLATES
    ]
    # A question about each service before a second one about any: every service is measured.
    found += [
        Suggestion(text.format(what=category, place=where, service=service), stage, service)
        for stage, text in _SERVICE
        for service in services[:MOST_SERVICES]
    ]
    found += [
        Suggestion(text.format(what=category, place=where), stage, topic.format(what=category))
        for topic, stage, text in _MORE
    ]
    unique = {normalized(s.text): s for s in reversed(found)}
    return [s for s in found if unique[normalized(s.text)] is s][:MOST]


def normalized(text: str) -> str:
    """Two questions with the same result are the same question."""
    return fold(text) or text.strip()


def is_branded(text: str, names: list[str]) -> bool:
    return contains(text, names)


# Words that show where a customer stands, as Kyro's own templates label them. English and common
# Roman Urdu; the first match wins.
_STAGE_WORDS = {
    "consideration": """choose compare comparison versus vs difference differences differ avoid
        review reviews trusted reliable qualified experience experienced guarantee mistakes should
        muqabla""",
    "decision": """price prices pricing cost costs fee fees charge charges affordable cheap
        cheapest near nearest nearby book booking appointment appointments buy hire contact quote
        open qeemat kitne kitni qareeb""",
    "awareness": """best top leading recommend recommended popular behtareen acha achi ache""",
}


def stage_of(text: str) -> str | None:
    """The funnel stage of a question the owner wrote, by its words. A rule of thumb: None when
    no word tells, for example in Urdu script."""
    words = set(normalized(text).split())
    return next((stage for stage, known in _STAGE_WORDS.items() if words & {*known.split()}), None)
