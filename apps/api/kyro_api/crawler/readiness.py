"""Readiness: how well a site's own pages can be found, read and quoted (FR-2.9, Algorithm 5).

A checklist of the site, not a measurement of any assistant. The five parts and their points come
from BR-24. The limits inside the checks are design defaults, not validated values (D-029).
"""

from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass
from typing import Any, Literal
from urllib.parse import urlsplit

from kyro_api.crawler.embed import Embedder, Vector, cosine
from kyro_api.crawler.extract import THIN_WORDS, Content, types
from kyro_api.crawler.robots import SEARCH_BOTS

RUBRIC_VERSION = "2026-12-1"

# From eval/relevance.py: passages that answer a question have a median similarity of 0.79, and
# 90% of those that do not stay below 0.31 (W-05).
RELEVANCE_LOW, RELEVANCE_HIGH = 0.30, 0.80
# Stricter than the best single limit, because the best of many questions is taken.
SAME_QUESTION = 0.45

Category = Literal["content", "relevance", "entity", "faq", "access"]
Band = Literal["critical", "foundation", "good", "excellent"]
BANDS: tuple[tuple[float, Band], ...] = ((85, "excellent"), (65, "good"), (40, "foundation"))

_PROFILE_SITES = (
    "facebook.com", "instagram.com", "linkedin.com", "youtube.com", "x.com", "twitter.com",
    "tiktok.com", "google.com", "goo.gl", "maps.app.goo.gl", "tripadvisor.com", "trustpilot.com",
    "wikipedia.org", "wikidata.org", "github.com", "crunchbase.com",
)  # fmt: skip
# The types of schema.org that describe a business itself.
ORGANIZATION_WORDS = (
    "Organization", "Business", "Corporation", "Store", "Shop", "School", "College", "University",
    "Dentist", "Physician", "Clinic", "Hospital", "Pharmacy", "Restaurant", "Cafe", "Bakery",
    "Hotel", "Attorney", "Notary", "Service", "Agency", "Agent", "Salon", "Spa", "Gym", "Club",
    "Contractor", "Plumber", "Electrician", "Dealer", "Repair",
)  # fmt: skip


@dataclass(frozen=True)
class Profile:
    name: str
    category: str
    city: str = ""
    aliases: tuple[str, ...] = ()


@dataclass(frozen=True)
class Check:
    id: str
    category: Category
    label: str
    points: float
    max_points: float  # Zero for a check that is shown but not scored.
    detail: str


@dataclass(frozen=True)
class Site:
    pages: Sequence[Content]
    vectors: Sequence[Vector]  # Of all passages of all pages, in order.
    robots_reachable: bool = True
    blocked_bots: Sequence[str] = ()
    has_llms_txt: bool = False


@dataclass(frozen=True)
class Report:
    score: float
    band: Band
    checks: list[Check]

    def checks_json(self) -> list[dict[str, Any]]:
        return [asdict(check) for check in self.checks]


def assess(site: Site, profile: Profile, questions: Sequence[str], embed: Embedder) -> Report:
    if not site.pages or not questions:
        raise ValueError("readiness needs at least one page and one question")
    checks = [
        *_content(site.pages),
        *_relevance(site, questions, embed),
        *_entity(site.pages, profile),
        *_access(site),
    ]
    score = round(sum(check.points for check in checks), 2)
    band: Band = next((name for limit, name in BANDS if score >= limit), "critical")
    return Report(score, band, checks)


def _check(
    id: str, category: Category, label: str, share: float, max_points: float, detail: str
) -> Check:
    points = round(max(0.0, min(1.0, share)) * max_points, 2)
    return Check(id, category, label, points, max_points, detail)


def _of(count: int, total: int, what: str) -> str:
    return f"{count} of {total} {'page' if total == 1 else 'pages'} {what}."


def _content(pages: Sequence[Content]) -> Iterable[Check]:
    total = len(pages)

    long_enough = sum(not page.thin for page in pages)
    yield _check(
        "word_count", "content", "Enough text", long_enough / total, 5,
        _of(long_enough, total, f"with at least {THIN_WORDS} words"),
    )  # fmt: skip

    lengths = [length for page in pages if (length := sentence_length(page.text))]
    average = sum(lengths) / len(lengths) if lengths else 0
    # Full points up to 20 words, none from 35: sentence length works in every language, unlike
    # readability formulas made for English.
    yield _check(
        "readability", "content", "Short sentences", (35 - average) / 15 if lengths else 0, 5,
        f"Sentences have {average:.0f} words on average." if lengths else "No sentences found.",
    )  # fmt: skip

    def structure(page: Content) -> float:
        levels = {level for level, _ in page.headings}
        return 0.5 * (1 in levels) + 0.5 * bool(levels & {2, 3})

    clear = sum(structure(page) == 1 for page in pages)
    yield _check(
        "headings", "content", "Clear headings", sum(map(structure, pages)) / total, 5,
        _of(clear, total, "with a main heading and subheadings"),
    )  # fmt: skip

    lists = sum(page.has_list_or_table for page in pages)
    yield _check(
        "lists", "content", "Lists or tables", lists / total, 5,
        _of(lists, total, "with a list or a table"),
    )  # fmt: skip

    direct = sum(starts_with_answer(page) for page in pages)
    yield _check(
        "direct_answer", "content", "Starts with the answer", direct / total, 5,
        _of(direct, total, "with a short introduction under the main heading"),
    )  # fmt: skip


def sentence_length(text: str) -> float | None:
    """Average number of words. Short lines such as menu items are not sentences."""
    for mark in "!?\u061f\u06d4":  # Also the Urdu question mark and full stop.
        text = text.replace(mark, ".")
    sentences = [
        len(words)
        for line in text.split("\n")
        for part in line.split(". ")
        if len(words := part.split()) >= 4
    ]
    return sum(sentences) / len(sentences) if sentences else None


def starts_with_answer(page: Content) -> bool:
    first = next((p for p in page.passages if p.heading_path), None)
    lead = first or next(iter(page.passages), None)
    return lead is not None and 8 <= len(lead.text.split()) <= 80


def _relevance(site: Site, questions: Sequence[str], embed: Embedder) -> Iterable[Check]:
    wanted = embed(questions)
    total = len(questions)

    def scaled(question: Vector) -> float:
        best = max((cosine(question, vector) for vector in site.vectors), default=0.0)
        return max(0.0, min(1.0, (best - RELEVANCE_LOW) / (RELEVANCE_HIGH - RELEVANCE_LOW)))

    shares = [scaled(question) for question in wanted]
    covered = sum(share >= 0.5 for share in shares)
    yield _check(
        "relevance", "relevance", "Pages answer your questions", sum(shares) / total, 25,
        f"{covered} of {total} questions have a closely related passage on the pages read.",
    )  # fmt: skip

    known = [question for page in site.pages for question, _ in page.questions]
    found = embed(known) if known else []
    matched = sum(
        any(cosine(question, other) >= SAME_QUESTION for other in found) for question in wanted
    )
    yield _check(
        "faq", "faq", "Questions and answers", matched / total, 15,
        f"{matched} of {total} questions are asked and answered on the pages read."
        if known else "No questions with answers were found on the pages read.",
    )  # fmt: skip


def _entity(pages: Sequence[Content], profile: Profile) -> Iterable[Check]:
    home = pages[0]
    names = [name for name in (profile.name, *profile.aliases) if name]
    title_and_heading = " ".join(
        [home.title, *(text for level, text in home.headings if level == 1)]
    )
    named = _contains(title_and_heading, names)
    yield _check(
        "name_on_home", "entity", "Name on the home page", named, 5,
        "The title or main heading names the business."
        if named else "The title and main heading of the home page do not name the business.",
    )  # fmt: skip

    own = [node for page in pages for node in page.jsonld if is_organization(node)]
    in_data = any(_contains(str(node.get("name", "")), names) for node in own)
    yield _check(
        "name_in_data", "entity", "Name in structured data", in_data, 3,
        "Structured data names the business."
        if in_data else "No structured data names the business.",
    )  # fmt: skip

    home_text = f"{title_and_heading} {home.description} {home.text}"
    category = _mentions(home_text, profile.category)
    yield _check(
        "category", "entity", "What you do", category, 4,
        f"The home page says “{profile.category}”."
        if category else f"The home page does not say “{profile.category}”.",
    )  # fmt: skip

    everything = " ".join(f"{page.title} {page.text} {page.footer}" for page in pages)
    if profile.city:
        city = _contains(everything, [profile.city])
        detail = (
            f"The pages mention {profile.city}." if city
            else f"The pages do not mention {profile.city}."
        )  # fmt: skip
        yield _check("city", "entity", "Where you are", city, 4, detail)
    else:
        yield _check("city", "entity", "Where you are", 0, 4, "No city has been entered.")

    paths = [urlsplit(page.url).path.lower() for page in pages]
    links = [urlsplit(link).path.lower() for page in pages for link in page.links]
    about = any(word in path for path in [*paths, *links] for word in ("about", "contact"))
    yield _check(
        "about_page", "entity", "About or contact page", about, 4,
        "An About or Contact page is linked."
        if about else "No link to an About or Contact page was found.",
    )  # fmt: skip


def is_organization(node: dict[str, Any]) -> bool:
    return any(name.endswith(ORGANIZATION_WORDS) for name in types(node))


def _contains(text: str, words: Iterable[str]) -> bool:
    folded = f" {_fold(text)} "
    return any(_fold(word) and f" {_fold(word)} " in folded for word in words)


def _mentions(text: str, phrase: str) -> bool:
    """Every word of the phrase, in any order. "Accountant" counts for "accountants"."""
    known = {word.removesuffix("s") for word in _fold(text).split()}
    words = _fold(phrase).split()
    return bool(words) and all(word.removesuffix("s") in known for word in words)


def _fold(text: str) -> str:
    """Letters and digits of any script, in lower case, with single spaces."""
    return " ".join("".join(c if c.isalnum() else " " for c in text.casefold()).split())


def _access(site: Site) -> Iterable[Check]:
    pages, total = site.pages, len(site.pages)
    organization = any(is_organization(node) for page in pages for node in page.jsonld)
    valid = sum(bool(page.jsonld) and not page.invalid_jsonld for page in pages)
    broken = sum(page.invalid_jsonld > 0 for page in pages)
    detail = _of(valid, total, "with valid structured data")
    if broken:
        detail += f" {_of(broken, total, 'with a block that cannot be read')}"
    if not organization:
        detail += " None describes the business."
    yield _check(
        "structured_data", "access", "Structured data",
        0.5 * organization + 0.5 * valid / total, 6, detail,
    )  # fmt: skip

    if site.robots_reachable:
        share = 1 - len(site.blocked_bots) / len(SEARCH_BOTS)
        blocked = ", ".join(site.blocked_bots)
        detail = (
            f"robots.txt keeps out {blocked}." if blocked
            else "robots.txt lets the assistants' search robots in."
        )  # fmt: skip
    else:
        share, detail = 0, "robots.txt could not be read, so robots may stay away."
    yield _check("bots", "access", "Open to AI search robots", share, 3, detail)

    readable = sum(not page.needs_javascript and not page.noindex for page in pages)
    detail = _of(readable, total, "can be read without a browser and may be indexed")
    yield _check("readable", "access", "Readable pages", readable / total, 3, detail)

    profiles = {
        host
        for page in pages
        for link in _profile_links(page)
        if (host := _profile_site(link)) is not None
    }
    yield _check(
        "profiles", "access", "Profiles on other sites", len(profiles) / 3, 3,
        f"The pages link to {len(profiles)} kinds of outside profile."
        if len(profiles) != 1 else "The pages link to 1 kind of outside profile.",
    )  # fmt: skip

    yield Check(
        "llms_txt", "access", "llms.txt", 0, 0,
        ("The site has this file." if site.has_llms_txt else "The site does not have this file.")
        + " Not scored: no assistant has confirmed that it uses it.",
    )  # fmt: skip


def _profile_links(page: Content) -> Iterable[str]:
    yield from page.links
    for node in page.jsonld:
        same = node.get("sameAs")
        yield from (str(link) for link in (same if isinstance(same, list) else [same]) if link)


def _profile_site(link: str) -> str | None:
    try:
        host = (urlsplit(link).hostname or "").removeprefix("www.")
    except ValueError:
        return None
    return next(
        (site for site in _PROFILE_SITES if host == site or host.endswith(f".{site}")), None
    )
