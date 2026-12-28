"""The evidence store and its visible list (FR-4.12, BR-25, API-26, FT-29, FT-83).

Three sources: facts read from the brand's own pages, facts the owner adds, and external facts
with their address. The fact guard accepts a number, a quotation or a name only when it is here
or on the page being rewritten. A deleted fact is never used again, and never comes back with a
later crawl: one fact is stored once per brand, by its folded text.
"""

import re
from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

import psycopg
from fastapi import APIRouter, Path
from psycopg.rows import dict_row
from pydantic import BaseModel, Field, HttpUrl, model_validator

from kyro_api.auth import CurrentUser
from kyro_api.brands import Input, OwnBrand, limits
from kyro_api.db import Database, user_transaction
from kyro_api.entitlements import PART
from kyro_api.errors import problem, responses
from kyro_api.improve.diagnose import has_specifics
from kyro_api.text import text_key

router = APIRouter(prefix="/api/brands/{brand_id}", tags=["improve"])
Connection = psycopg.Connection[Any]

FACTS_PER_PAGE = 8
MAX_CRAWLED_FACTS = 300
FACT_WORDS = (4, 40)
MAX_FACT_CHARACTERS = 500
_SENTENCE = re.compile(r"(?<=[.!?\u06d4\u061f])\s+|\n+")


def sentences(text: str) -> list[str]:
    return [part.strip() for part in _SENTENCE.split(text) if part.strip()]


def facts_in(text: str) -> list[str]:
    """Sentences that state something checkable: a price, a duration, a year or a count with
    its unit, in 4 to 40 words. A design default to calibrate on labelled pages."""
    found = []
    for sentence in sentences(text):
        words = len(sentence.split())
        if FACT_WORDS[0] <= words <= FACT_WORDS[1] and has_specifics(sentence):
            found.append(sentence[:MAX_FACT_CHARACTERS])
    return found


def refresh_crawled_facts(connection: Connection, brand_id: UUID) -> int:
    """After a crawl of the brand: facts from current passages, at most a few per page. Facts no
    longer on any page are set aside, and come back if a later crawl finds them. Runs as the
    server, which alone may write crawled facts."""
    rows = connection.execute(
        """
        select s.id, s.text, p.url from passages s join pages p on p.id = s.page_id
        where s.brand_id = %s and s.removed_at is null and p.competitor_id is null
          and p.gone_at is null
        order by p.depth nulls last, p.url, s.position
        """,
        (brand_id,),
    ).fetchall()
    per_page: dict[str, int] = {}
    seen: dict[str, tuple[UUID, str, str]] = {}
    for passage_id, text, url in rows:
        for fact in facts_in(text):
            key = text_key(fact)
            if key in seen or per_page.get(url, 0) >= FACTS_PER_PAGE:
                continue
            if len(seen) >= MAX_CRAWLED_FACTS:
                break
            seen[key] = (passage_id, fact, url)
            per_page[url] = per_page.get(url, 0) + 1
    with connection.transaction():
        with connection.cursor() as cursor:
            cursor.executemany(
                """
                insert into evidence_items (brand_id, source, text, text_key, passage_id, url)
                values (%s, 'crawled', %s, %s, %s, %s)
                on conflict (brand_id, text_key) where text_key is not null do update
                  set passage_id = excluded.passage_id, url = excluded.url, gone_at = null
                  where evidence_items.source = 'crawled'
                """,
                [
                    (brand_id, fact, key, passage_id, url)
                    for key, (passage_id, fact, url) in seen.items()
                ],
            )
        connection.execute(
            "update evidence_items set gone_at = now() where brand_id = %s and source = 'crawled' "
            "and gone_at is null and deleted_at is null and not text_key = any(%s)",
            (brand_id, list(seen)),
        )
    return len(seen)


class Fact(BaseModel):
    id: UUID
    source: Literal["crawled", "user", "external"]
    text: str
    url: str | None
    created_at: datetime


class NewFact(Input):
    text: str = Field(min_length=3, max_length=MAX_FACT_CHARACTERS)
    source: Literal["user", "external"] = "user"
    url: HttpUrl | None = None

    @model_validator(mode="after")
    def external_needs_url(self) -> "NewFact":
        # FR-4.12: an external fact without its address cannot be saved.
        if self.source == "external" and self.url is None:
            raise ValueError("an external fact needs the address it comes from")
        if self.source == "user":
            self.url = None
        return self


# Facts in use: not deleted, and for crawled ones still on a page (FR-4.11).
LIVE = "deleted_at is null and gone_at is null"


@router.get("/evidence", operation_id="listEvidence", responses=responses(401, 402, 403, 404))
def list_evidence(brand: OwnBrand, user: CurrentUser, connection: Database) -> list[Fact]:
    """API-26: the visible evidence list, owner-provided facts first."""
    limits(connection, user).require("improve_diagnosis", PART)
    with user_transaction(connection, user), connection.cursor(row_factory=dict_row) as cursor:
        rows = cursor.execute(
            f"select id, source, text, url, created_at from evidence_items "  # noqa: S608
            f"where brand_id = %s and {LIVE} "
            "order by source = 'crawled', created_at desc, id",
            (brand.id,),
        ).fetchall()
    return [Fact.model_validate(row) for row in rows]


def _add(connection: Connection, brand_id: UUID, body: NewFact) -> Fact:
    key = text_key(body.text)
    if not key:
        raise problem(400, "empty_fact", "Write the fact in words.")
    with connection.cursor(row_factory=dict_row) as cursor:
        known = cursor.execute(
            "select id, deleted_at from evidence_items where brand_id = %s and text_key = %s",
            (brand_id, key),
        ).fetchone()
        if known is not None and known["deleted_at"] is None:
            raise problem(409, "fact_exists", "This fact is already in your evidence list.")
        if known is not None:
            # A deleted fact keeps its row so that crawls do not bring it back; adding it again
            # by hand is the owner's own choice.
            raise problem(
                409, "fact_deleted", "You deleted this fact. Write it differently to add it again."
            )
        row = cursor.execute(
            "insert into evidence_items (brand_id, source, text, text_key, url) "
            "values (%s, %s, %s, %s, %s) returning id, source, text, url, created_at",
            (brand_id, body.source, body.text, key, str(body.url) if body.url else None),
        ).fetchone()
    return Fact.model_validate(row)


@router.post(
    "/evidence",
    status_code=201,
    operation_id="addEvidence",
    responses=responses(400, 401, 402, 403, 404, 409),
)
def add_evidence(body: NewFact, brand: OwnBrand, user: CurrentUser, connection: Database) -> Fact:
    """Add fact. Adding facts is part of the fixes, so it starts on Starter."""
    limits(connection, user).require("improve_fixes")
    with user_transaction(connection, user):
        return _add(connection, brand.id, body)


def _delete(connection: Connection, brand_id: UUID, fact_id: UUID) -> None:
    row = connection.execute(
        "update evidence_items set deleted_at = now() "
        "where id = %s and brand_id = %s and deleted_at is null returning id",
        (fact_id, brand_id),
    ).fetchone()
    if row is None:
        raise problem(404, "fact_not_found", "We can't find this fact.")


@router.patch(
    "/evidence/{fact_id}",
    operation_id="editEvidence",
    responses=responses(400, 401, 402, 403, 404, 409),
)
def edit_evidence(
    body: NewFact,
    brand: OwnBrand,
    user: CurrentUser,
    connection: Database,
    fact_id: Annotated[UUID, Path()],
) -> Fact:
    """An edit deletes the old fact and adds the new one, in one step: the old wording is never
    used again, and the history of what was generated from it stays true."""
    limits(connection, user).require("improve_fixes")
    with user_transaction(connection, user):
        _delete(connection, brand.id, fact_id)
        return _add(connection, brand.id, body)


@router.delete(
    "/evidence/{fact_id}",
    status_code=204,
    operation_id="deleteEvidence",
    responses=responses(401, 402, 403, 404),
)
def delete_evidence(
    brand: OwnBrand, user: CurrentUser, connection: Database, fact_id: Annotated[UUID, Path()]
) -> None:
    """A deleted fact is absent from every later context pack and check (FT-83). Free can view
    the list but not change it."""
    limits(connection, user).require("improve_fixes")
    with user_transaction(connection, user):
        _delete(connection, brand.id, fact_id)
