"""Off-Site progress: the summary strip, weekly changes, and the system's Verified status
(FR-7.5, FR-7.9, FT-90, BR-34, BR-44, D-090).

Everything is re-read from stored answers and tasks, so a refresh costs nothing (BR-44). Only
this weekly job sets Verified: a Done action becomes Verified when, in answers given after it
was marked Done, its source is cited in an answer that names the brand. That is an observation
before and after, not proof that the action caused it, and it is labelled so on the screen.
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any, Literal
from uuid import UUID

import psycopg
from fastapi import APIRouter
from pydantic import BaseModel

from kyro_api.auth import CurrentUser
from kyro_api.brands import OwnBrand, limits
from kyro_api.db import Database, user_transaction
from kyro_api.errors import responses
from kyro_api.offsite import answers
from kyro_api.offsite.gaps import GAP_KINDS, gaps
from kyro_api.offsite.reviews import GROUPS
from kyro_api.offsite.sources import classify
from kyro_api.offsite.threads import threads

router = APIRouter(prefix="/api/brands/{brand_id}/offsite", tags=["offsite"])
Connection = psycopg.Connection[Any]
SourceKind = Literal["reddit", "directory", "review", "media", "video", "forum"]
_SHOWN: tuple[str, ...] = ("reddit", "forum", *GAP_KINDS)


@dataclass(frozen=True)
class Cited:
    key: str
    kind: str
    url: str
    title: str | None


def _cited(found: tuple[answers.Answer, ...]) -> dict[str, Cited]:
    keys: dict[str, Cited] = {}
    for answer in found:
        for citation in answer.citations:
            source = classify(citation.url)
            if source.kind in _SHOWN and source.key not in keys:
                keys[source.key] = Cited(source.key, source.kind, citation.url, citation.title)
    return keys


class Change(BaseModel):
    key: str  # A domain, or a Reddit thread's path.
    kind: SourceKind
    url: str
    title: str | None


class WeeklyChanges(BaseModel):
    week: date | None
    previous_week: date | None  # None: changes appear after the second week.
    new: list[Change]
    lost: list[Change]
    data_as_of: datetime | None


def changes(window: answers.Window) -> WeeklyChanges:
    """FR-7.9, FT-90: the difference between the last two weekly citation sets."""
    if len(window.weeks) < 2:
        return WeeklyChanges(week=window.weeks[0] if window.weeks else None, previous_week=None,
                             new=[], lost=[], data_as_of=window.data_as_of)  # fmt: skip
    latest, before = window.weeks[0], window.weeks[1]
    now = _cited(window.latest)
    then = _cited(tuple(a for a in window.answers if a.week == before))

    def rows(keys: set[str], found: dict[str, Cited]) -> list[Change]:
        return [Change(key=k, kind=found[k].kind, url=found[k].url, title=found[k].title)
                for k in sorted(keys)]  # fmt: skip

    return WeeklyChanges(
        week=latest, previous_week=before, new=rows(set(now) - set(then), now),
        lost=rows(set(then) - set(now), then), data_as_of=window.data_as_of,
    )  # fmt: skip


@router.get("/changes", operation_id="getOffsiteChanges", responses=responses(401, 403, 404))
def get_changes(brand: OwnBrand, user: CurrentUser, connection: Database) -> WeeklyChanges:
    with user_transaction(connection, user):
        window = answers.load(connection, brand.id)
    return changes(window)


class OffsiteSummary(BaseModel):
    gaps_open: int  # Current citation gaps the owner has not started.
    threads_cited: int
    actions: int  # Current gaps, threads and review platforms, and past actions.
    done_or_verified: int
    percent_done: int | None  # None when there is no action yet.
    data_as_of: datetime | None


@router.get("/summary", operation_id="getOffsiteSummary", responses=responses(401, 403, 404))
def get_summary(brand: OwnBrand, user: CurrentUser, connection: Database) -> OffsiteSummary:
    """FR-7.5: from the same stored data as the sections; marking Done moves it at once."""
    shown = limits(connection, user).limit("offsite_gaps_shown")
    with user_transaction(connection, user):
        window = answers.load(connection, brand.id)
        tasks = dict(connection.execute(
            "select dedupe_key, status from tasks where brand_id = %s and module = 'off_site' "
            "and dismissed_at is null", (brand.id,),
        ).fetchall())  # fmt: skip
    found = gaps(window)
    visible = found if shown is None else found[:shown]
    cited = threads(window, datetime.now(UTC))
    platforms = {GROUPS.get(c.key, c.key) for a in window.latest for c in
                 (classify(x.url) for x in a.citations) if c.kind == "review"}  # fmt: skip
    keys = ({f"offsite:gap:{g.key}" for g in visible}
            | {f"offsite:reddit:{t.key}" for t in cited}
            | {f"offsite:review:{p}" for p in platforms}
            | {k for k, s in tasks.items() if s != "open"})  # fmt: skip
    done = sum(tasks.get(k) in ("done", "verified") for k in keys)
    return OffsiteSummary(
        gaps_open=sum(tasks.get(f"offsite:gap:{g.key}", "open") == "open" for g in visible),
        threads_cited=len(cited), actions=len(keys), done_or_verified=done,
        percent_done=round(100 * done / len(keys)) if keys else None,
        data_as_of=window.data_as_of,
    )  # fmt: skip


# The weekly job -----------------------------------------------------------------------------


def to_verify(connection: Connection) -> list[UUID]:
    """Brands with an Off-Site action marked Done."""
    return [b for (b,) in connection.execute(
        "select distinct brand_id from tasks where module = 'off_site' and status = 'done' "
        "and dismissed_at is null"
    )]  # fmt: skip


def _source_of(dedupe_key: str) -> tuple[str, str]:
    kind, _, key = dedupe_key.removeprefix("offsite:").partition(":")
    return kind, key


def verify(connection: Connection, brand_id: UUID) -> int:
    """BR-34: Verified only by the system, from answers given after the owner marked it Done."""
    done = connection.execute(
        "select t.id, t.dedupe_key, (select max(e.created_at) from task_events e "
        "where e.task_id = t.id and e.to_status = 'done') from tasks t where t.brand_id = %s "
        "and t.module = 'off_site' and t.status = 'done' and t.dismissed_at is null",
        (brand_id,),
    ).fetchall()
    if not done:
        return 0
    window = answers.load(connection, brand_id)
    verified = 0
    for task_id, dedupe_key, since in done:
        kind, key = _source_of(dedupe_key)
        seen = any(
            _matches(kind, key, citation.url)
            for answer in window.latest
            if answer.names_brand and (since is None or answer.answered_at > since)
            for citation in answer.citations
        )
        if not seen:
            continue
        with connection.transaction():
            moved = connection.execute(
                "update tasks set status = 'verified' where id = %s and status = 'done' "
                "returning id",
                (task_id,),
            ).fetchone()
            if moved:
                connection.execute(
                    "insert into task_events (brand_id, task_id, from_status, to_status, actor) "
                    "values (%s, %s, 'done', 'verified', 'system')",
                    (brand_id, task_id),
                )
                verified += 1
    return verified


def _matches(kind: str, key: str, url: str) -> bool:
    source = classify(url)
    if kind == "review":
        return source.kind == "review" and GROUPS.get(source.key, source.key) == key
    if kind == "reddit":
        return source.kind == "reddit" and source.key == key
    return source.key == key
