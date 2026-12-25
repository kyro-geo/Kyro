"""Page Builder API: the patterns list (FR-6.1, FT-40, FT-68, D-101).

Reading the list is free and open to every plan: the patterns come from the owner's own tracked
prompts. On Free the screen shows the lock page, on Starter the list with the batch locked; every
step that builds pages checks the `page_builder` feature on the server (BR-41, BR-46).
"""

from datetime import datetime
from typing import Any, Literal
from urllib.parse import urlsplit
from uuid import UUID

import psycopg
from fastapi import APIRouter
from pydantic import BaseModel

from kyro_api.auth import CurrentUser
from kyro_api.brands import OwnBrand, limits
from kyro_api.db import Database, user_transaction
from kyro_api.errors import responses
from kyro_api.page_builder.patterns import Pattern, Priority, Prompt, covered, detect, priority

router = APIRouter(prefix="/api/brands/{brand_id}/page-builder", tags=["page-builder"])
Connection = psycopg.Connection[Any]
Status = Literal["open", "in_progress", "done", "verified"]
WEEKS = 4  # The answers that count for a pattern's priority.


class PatternRow(BaseModel):
    key: str
    name: str  # "plumber in {city}"
    variables: list[str]
    location: bool
    prompts: list[str]  # The matching prompts, as the owner wrote them.
    example: str
    priority: Priority
    status: Status
    why: list[str]
    existing_pages: int  # Value sets that already have a page on the site.
    task_id: UUID | None
    template_id: UUID | None


class Patterns(BaseModel):
    patterns: list[PatternRow]
    can_build: bool  # The plan has Page Builder; the UI mirrors it (BR-46).
    single_location: bool  # No location pattern: a few strong pages beat many thin ones.
    data_as_of: datetime | None  # The latest prompt change or measured answer.


def _prompts(connection: Connection, brand_id: UUID) -> list[Prompt]:
    rows = connection.execute(
        "select id, text from prompts where brand_id = %s and status <> 'removed' "
        "and not is_branded order by created_at, id",
        (brand_id,),
    ).fetchall()
    return [Prompt(str(row[0]), row[1]) for row in rows]


def _named(connection: Connection, brand_id: UUID, ids: list[str]) -> tuple[int, int]:
    """Answers of the last WEEKS weeks to these prompts, and how many named the brand."""
    row = connection.execute(
        "select count(*), count(*) filter (where exists (select 1 from mentions m "
        "where m.run_id = r.id and m.is_own)) from probe_runs r where r.brand_id = %s "
        "and r.prompt_id = any(%s::uuid[]) and r.status = 'succeeded' "
        "and r.spot_check_id is null and r.run_no = 1 "
        "and r.week > (current_date - %s * 7)",
        (brand_id, ids, WEEKS),
    ).fetchone()
    return (int(row[0]), int(row[1])) if row else (0, 0)


def _row(connection: Connection, brand_id: UUID, pattern: Pattern, paths: list[str],
         stored: dict[str, tuple[UUID, Status, UUID | None]]) -> PatternRow:  # fmt: skip
    ids = [p.id for p in pattern.prompts]
    answers, named = _named(connection, brand_id, ids)
    sets = len({tuple(v) for v in pattern.values.values()})
    existing = covered(pattern, paths)
    why = [f"{len(ids)} tracked questions follow this pattern."]
    if answers:
        why.append(f"You were named in {named} of {answers} answers to them in the last "
                   f"{WEEKS} weeks.")  # fmt: skip
    if existing:
        why.append(f"Your site already has pages for {existing} of {sets} of them.")
    task = stored.get(pattern.key)
    return PatternRow(
        key=pattern.key, name=pattern.name, variables=pattern.variables,
        location=pattern.location, prompts=[p.text for p in pattern.prompts],
        example=pattern.example,
        priority=priority(len(ids), named if answers else None, answers, existing, sets),
        status=task[1] if task else "open",
        why=why, existing_pages=existing, task_id=task[0] if task else None,
        template_id=task[2] if task else None,
    )  # fmt: skip


def load_patterns(connection: Connection, brand_id: UUID) -> list[PatternRow]:
    found = detect(_prompts(connection, brand_id))
    paths = [
        urlsplit(row[0]).path
        for row in connection.execute(
            "select url from pages where brand_id = %s and competitor_id is null "
            "and gone_at is null",
            (brand_id,),
        )
    ]
    stored = {
        row[0]: (row[1], row[2], row[3])
        for row in connection.execute(
            "select t.dedupe_key, t.id, t.status, p.id from tasks t "
            "left join pb_templates p on p.task_id = t.id "
            "where t.brand_id = %s and t.module = 'page_builder' and t.dismissed_at is null",
            (brand_id,),
        )
    }
    rows = [_row(connection, brand_id, pattern, paths, stored) for pattern in found]
    order = {"high": 0, "medium": 1, "low": 2}
    # FR-6.1: patterns the site already follows first, then by priority.
    rows.sort(key=lambda r: (r.existing_pages == 0, order[r.priority], -len(r.prompts)))
    return rows


@router.get("/patterns", operation_id="listPagePatterns", responses=responses(401, 403, 404))
def list_patterns(brand: OwnBrand, user: CurrentUser, connection: Database) -> Patterns:
    """FR-6.1: patterns of three or more similar tracked prompts, with their priority and
    status. Free to read on every plan."""
    rights = limits(connection, user)
    with user_transaction(connection, user):
        rows = load_patterns(connection, brand.id)
        row = connection.execute(
            "select greatest((select max(created_at) from prompts where brand_id = %(b)s), "
            "(select max(answered_at) from probe_runs where brand_id = %(b)s))",
            {"b": brand.id},
        ).fetchone()
    return Patterns(
        patterns=rows,
        can_build=rights.allows("page_builder"),
        single_location=not any(r.location for r in rows),
        data_as_of=row[0] if row else None,
    )
