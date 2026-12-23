"""The reusable page template (FR-6.2, BR-41, FT-20, FT-40, D-101).

Kyro drafts a fixed structure the owner can edit: a title, the answer-first opening (written for
each page from that row's facts), the row's facts, "How we work" and other fixed sections, an
optional FAQ and a link to the hub page. Fixed text holds per-page variables as marked
`{{ variable }}` placeholders and nothing else: no Jinja2 statements, filters or attributes, so a
template can only substitute text. Rendering uses a sandboxed Jinja2 environment that escapes
every value, and the result is text to show and export, never run (CLAUDE.md Section 2.9).
"""

import re
from html import escape
from typing import Annotated

from jinja2 import StrictUndefined
from jinja2.sandbox import SandboxedEnvironment
from pydantic import BaseModel, ConfigDict, Field

from kyro_api.page_builder.patterns import SLOT, Pattern, slugify

MAX_SECTIONS = 4
# Names a template may use besides the pattern's own variables.
BRAND = "brand"
_PLACEHOLDER = re.compile(r"\{\{\s*([a-z][a-z0-9_]{0,30})\s*\}\}")
_ANY_JINJA = re.compile(r"\{[{%#]|[}%#]\}")
_SLUG_PART = re.compile(r"\{([a-z][a-z0-9_]{0,30})\}")
_TEXT = SandboxedEnvironment(autoescape=False, undefined=StrictUndefined)

Line = Annotated[str, Field(min_length=1, max_length=300)]


class Section(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    heading: Line
    text: str = Field(min_length=1, max_length=2_000)


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: Line
    facts_heading: Line
    sections: list[Section] = Field(max_length=MAX_SECTIONS)
    faq: bool  # FR-6.2: a FAQ block only where it fits; its answer is written per page.
    faq_question: str = Field(default="", max_length=300)
    meta_title: Line
    hub_title: Line


class TemplateError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def _human(name: str) -> str:
    return name.replace("_", " ").rstrip("0123456789")


def draft(pattern: Pattern) -> tuple[Body, str]:
    """The first template for a pattern, and its slug pattern. Free: no model is called."""
    names = iter(pattern.variables)
    title = " ".join(
        "{{ " + next(names) + " }}" if part == SLOT else part for part in pattern.frame
    )
    title = title[:1].upper() + title[1:]
    place = next((v for v in pattern.variables if v in ("city", "area")), None)
    audience = next((v for v in pattern.variables if v == "audience"), None)
    if place:
        facts_heading = "Working with clients in {{ " + place + " }}"
        question = "Do you serve clients in {{ " + place + " }}?"
    elif audience:
        facts_heading = "What matters for {{ " + audience + " }}"
        question = "Who needs this most?"
    else:
        facts_heading = "What to know"
        question = "What should I ask before I start?"
    body = Body(
        title=title,
        facts_heading=facts_heading,
        sections=[Section(heading="How we work", text="[DESCRIBE HOW YOU WORK WITH CLIENTS]")],
        faq=True,
        faq_question=question,
        meta_title=title + " | {{ brand }}",
        hub_title="All our " + _human(pattern.variables[0]) + " pages",
    )
    names = iter(pattern.variables)
    slug = "-".join(
        "{" + next(names) + "}" if part == SLOT else slugify(part) for part in pattern.frame
    )
    return body, slug[:200]


def _fields(body: Body) -> list[str]:
    texts = [body.title, body.facts_heading, body.meta_title, body.hub_title, body.faq_question]
    for section in body.sections:
        texts += [section.heading, section.text]
    return texts


def check(body: Body, slug_pattern: str, variables: list[str]) -> None:
    """FR-6.2: every variable stands in the title and the slug, as a marked placeholder; only
    known names; nothing but placeholders."""
    if not variables:
        raise TemplateError("no_variable", "A pattern needs at least one variable.")
    allowed = {*variables, BRAND}
    for text in _fields(body):
        plain = _PLACEHOLDER.sub("", text)
        if _ANY_JINJA.search(plain):
            raise TemplateError(
                "bad_placeholder", "Use only placeholders like {{ city }} in the template."
            )
        unknown = set(_PLACEHOLDER.findall(text)) - allowed
        if unknown:
            raise TemplateError(
                "unknown_variable", f"This template has no variable {sorted(unknown)[0]}."
            )
    missing = [v for v in variables if v not in _PLACEHOLDER.findall(body.title)]
    if missing:
        raise TemplateError("variable_missing", f"Put {{{{ {missing[0]} }}}} in the title.")
    if body.faq and not body.faq_question:
        raise TemplateError("faq_question_missing", "Write the FAQ question, or turn the FAQ off.")
    parts = _SLUG_PART.findall(slug_pattern)
    fixed = _SLUG_PART.sub("", slug_pattern)
    if (
        sorted(parts) != sorted(set(parts))
        or set(parts) != set(variables)
        or not re.fullmatch(r"[a-z0-9-]*", fixed)
        or not fixed.strip("-")
    ):
        raise TemplateError(
            "bad_slug",
            "The address must hold each variable once, like plumber-in-{city}, and fixed words.",
        )


def fill(text: str, values: dict[str, str], *, html: bool) -> str:
    """One field with the row's values. HTML output escapes every value and the fixed text."""
    jinja = _PLACEHOLDER.sub(lambda m: "{{ " + m.group(1) + " }}", text)
    filled = str(_TEXT.from_string(jinja).render(**values))
    # Autoescape covers only the values: the owner's fixed text is escaped too, so no template
    # can put markup or a script into an exported page.
    return escape(filled, quote=True) if html else filled


def placeholders(text: str) -> list[str]:
    return _PLACEHOLDER.findall(text)


def slug(slug_pattern: str, values: dict[str, str]) -> str:
    filled = _SLUG_PART.sub(lambda m: slugify(values.get(m.group(1), "")), slug_pattern)
    return "-".join(part for part in filled.split("-") if part)[:200]


def slug_matcher(slug_pattern: str) -> re.Pattern[str]:
    """For the re-crawl: an address whose last part fits the slug pattern (FR-6.8)."""
    parts = _SLUG_PART.split(slug_pattern)
    regex = "".join(
        "[a-z0-9]+(?:-[a-z0-9]+)*" if i % 2 else re.escape(part) for i, part in enumerate(parts)
    )
    return re.compile(r"(?:^|/)" + regex + r"/?$")
