"""Heading and entity description suggestions (FR-4.4, FT-37, D-067).

Built from stored data only: the brand's profile, the page's crawled headings and the questions
the page is losing. No model is called and no credit is used. A missing fact is a typed
placeholder, never a guess. The owner copies what they want; Kyro never publishes it.
"""

import re
from dataclasses import dataclass, field
from typing import Any, Literal
from uuid import UUID

import psycopg
from fastapi import APIRouter
from pydantic import BaseModel

from kyro_api.auth import CurrentUser
from kyro_api.brands import OwnBrand, limits
from kyro_api.db import Database
from kyro_api.entitlements import PART
from kyro_api.errors import problem, responses

Connection = psycopg.Connection[Any]
MAX_H2 = 6
NAME, WHAT, WHERE = "[ADD BUSINESS NAME]", "[ADD WHAT YOU DO]", "[ADD CITY]"


@dataclass(frozen=True)
class Heading:
    level: Literal[1, 2]
    text: str
    reason: str


@dataclass
class Suggestion:
    entity: str
    outline: list[Heading] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def _key(text: str) -> str:
    return " ".join(re.sub(r"[^\w\s]", " ", text.casefold()).split())


def _question(text: str) -> str:
    text = " ".join(text.split()).rstrip("?.! ")
    return (text[:1].upper() + text[1:] + "?") if text else ""


def suggest(
    *,
    name: str | None,
    category: str | None,
    city: str | None,
    title: str | None,
    headings: list[tuple[int, str]],
    questions: list[str],
) -> Suggestion:
    """An entity line, an H1 when the page has none, and H2s for lost questions not yet covered."""
    where = city.strip() if city and city.strip() else WHERE
    what = category.strip().lower() if category and category.strip() else WHAT
    article = "an" if what[:1] in "aeiou" else "a"
    entity = f"{(name or '').strip() or NAME} is {article} {what} in {where}."
    out = Suggestion(entity)
    h1 = [t for level, t in headings if level == 1 and t.strip()]
    if not h1:
        text = (title or "").strip() or (
            f"{category.strip()} in {where}" if category and category.strip() else WHAT
        )
        out.outline.append(Heading(1, text, "The page has no H1, so assistants guess its topic."))
    elif len(h1) > 1:
        out.notes.append("The page has more than one H1. Keep one that names the main topic.")
    else:
        out.outline.append(Heading(1, h1[0], "Your H1. Keep it."))
    have = {_key(t) for _, t in headings}
    for question in questions:
        heading = _question(question)
        if heading and _key(heading) not in have and len(out.outline) <= MAX_H2:
            have.add(_key(heading))
            out.outline.append(
                Heading(
                    2,
                    heading,
                    "A question AI assistants are asked that this page does not "
                    "answer under its own heading yet.",
                )
            )
    if not headings:
        out.notes.append("The page has no headings. Start with the outline below.")
    return out


# The API -------------------------------------------------------------------------------------

router = APIRouter(prefix="/api/brands/{brand_id}", tags=["improve"])


class HeadingOut(BaseModel):
    level: Literal[1, 2]
    text: str
    reason: str


class StructureOut(BaseModel):
    page_id: UUID
    entity: str
    outline: list[HeadingOut]
    notes: list[str]
    current: list[tuple[int, str]]  # The page's headings as crawled.


@router.get("/pages/{page_id}/structure", operation_id="getPageStructure",
            responses=responses(401, 402, 403, 404))  # fmt: skip
def get_structure(
    page_id: UUID, brand: OwnBrand, user: CurrentUser, connection: Database
) -> StructureOut:
    """FR-4.4: suggested headings and an entity description for one of the brand's pages."""
    limits(connection, user).require("improve_diagnosis", PART)  # Free views it.
    row = connection.execute(
        "select p.title, p.headings, b.name, b.category, b.city from pages p "
        "join brands b on b.id = p.brand_id where p.brand_id = %s and p.id = %s "
        "and p.competitor_id is null",
        (brand.id, page_id),
    ).fetchone()
    if row is None:
        raise problem(404, "page_not_found", "We can't find this page.")
    title, raw, name, category, city = row
    headings = [(int(h[0]), str(h[1])) for h in raw if isinstance(h, list) and len(h) == 2]
    questions = [
        q
        for (q,) in connection.execute(
            "select distinct q.text from tasks t join prompts q on q.id = t.prompt_id "
            "where t.brand_id = %s and t.page_id = %s and t.dismissed_at is null "
            "and t.status in ('open', 'in_progress') order by q.text",
            (brand.id, page_id),
        )
    ]
    found = suggest(name=name, category=category, city=city, title=title, headings=headings,
                    questions=questions)  # fmt: skip
    return StructureOut(
        page_id=page_id, entity=found.entity, notes=found.notes, current=headings[:50],
        outline=[HeadingOut(level=h.level, text=h.text, reason=h.reason) for h in found.outline],
    )  # fmt: skip
