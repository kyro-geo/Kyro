"""Page Builder verification by slug pattern (FR-6.8, BR-34, BR-45, D-101).

After every crawl of the owner's site, `detect` looks for the pages of each downloaded batch:
the site's addresses that fit the template's slug pattern, then the one whose last part is that
page's own slug. A page found is "Applied detected" with its date; the pattern's first page found
dates the whole pattern. Kyro never publishes, so nothing is found until the owner adds a page.

The owner confirms the pattern is live (the shared task moves to Done). The weekly job then
compares how often the pattern's prompts mention the brand before and after the first page was
found, with 95% Wilson bands and at least two full weekly snapshots after (BR-45). Bands apart and
higher is Verified, set only by the system (BR-34); otherwise "No visible change yet" or
waiting. The wording is "observed after you published", never "caused" (BR-27).
"""

from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID

import psycopg
from fastapi import APIRouter
from pydantic import BaseModel

from kyro_api.auth import CurrentUser
from kyro_api.blog.live import WEEKS_OBSERVED_AFTER, weekly_points
from kyro_api.brands import OwnBrand, limits
from kyro_api.db import Database
from kyro_api.errors import problem, responses
from kyro_api.improve.live import Rate, State, WeekPoint, _rate, observe
from kyro_api.page_builder import template as templates

Connection = psycopg.Connection[Any]
MAX_PAGES = 2_000


def _last_part(url: str) -> str:
    return urlsplit(url).path.rstrip("/").rsplit("/", 1)[-1].lower()


def detect(connection: Connection, brand_id: UUID) -> int:
    """After a crawl: marks the downloaded pages now on the owner's site. Returns how many were
    found this time. Safe to run after every crawl."""
    patterns = connection.execute(
        "select p.id, p.slug_pattern from pb_templates p where p.brand_id = %s and exists "
        "(select 1 from pb_batches b where b.template_id = p.id and b.exported_at is not null)",
        (brand_id,),
    ).fetchall()
    if not patterns:
        return 0
    site = connection.execute(
        "select id, url from pages where brand_id = %s and competitor_id is null "
        "and gone_at is null order by first_seen_at desc limit %s",
        (brand_id, MAX_PAGES),
    ).fetchall()
    found = 0
    for template_id, slug_pattern in patterns:
        matcher = templates.slug_matcher(slug_pattern)
        fitting = {_last_part(url): page_id for page_id, url in site
                   if matcher.search(urlsplit(url).path.lower())}  # fmt: skip
        waiting = connection.execute(
            "select g.id, g.slug from pb_pages g join pb_batches b on b.id = g.batch_id "
            "where b.template_id = %s and b.exported_at is not null "
            "and g.generated_at is not null and g.detected_at is null",
            (template_id,),
        ).fetchall()
        for page_id, slug in waiting:
            live = fitting.get(slug)
            if live is not None:
                found += connection.execute(
                    "update pb_pages set live_page_id = %s, detected_at = now() "
                    "where id = %s and detected_at is null",
                    (live, page_id),
                ).rowcount
        connection.execute(
            "update pb_templates p set detected_pages = (select count(*) from pb_pages g "
            "join pb_batches b on b.id = g.batch_id where b.template_id = p.id "
            "and g.detected_at is not null), detected_at = coalesce(p.detected_at, "
            "(select min(g.detected_at) from pb_pages g join pb_batches b on b.id = g.batch_id "
            "where b.template_id = p.id)) where p.id = %s",
            (template_id,),
        )
    return found


# Verification ----------------------------------------------------------------------------------


class PatternObservation(BaseModel):
    template_id: UUID
    detected_at: datetime | None
    live_pages: int
    questions: list[str]
    state: State
    weeks_after: int
    before: Rate
    after: Rate
    weekly: list[WeekPoint]
    note: str  # Plain words; never a cause.


def observation(connection: Connection, brand_id: UUID, template_id: UUID) -> PatternObservation:
    row = connection.execute(
        "select detected_at, detected_pages, prompt_ids from pb_templates "
        "where brand_id = %s and id = %s",
        (brand_id, template_id),
    ).fetchone()
    if row is None:
        raise problem(404, "template_not_found", "We can't find this template.")
    detected, live_pages, prompt_ids = row
    questions, weekly = weekly_points(connection, brand_id, list(prompt_ids), detected)
    if detected is None:
        return PatternObservation(
            template_id=template_id, detected_at=None, live_pages=0, questions=questions,
            state="not_live", weeks_after=0, before=_rate(weekly[-4:]), after=_rate([]),
            weekly=weekly,
            note="None of these pages is on your site yet. We look after every crawl.",
        )  # fmt: skip
    this_week = datetime.now(UTC).date() - timedelta(days=datetime.now(UTC).weekday())
    state, note, before, after, weeks = observe(
        weekly, detected, until=this_week, max_after=WEEKS_OBSERVED_AFTER
    )
    if state in ("higher_after", "lower_after"):
        note = (f"Observed after you published: the pattern's questions mention you "
                f"{'more' if state == 'higher_after' else 'less'} often than before. This is "
                "an observation, not proof of cause: other changes and the engines' own "
                "updates also count.")  # fmt: skip
    return PatternObservation(
        template_id=template_id, detected_at=detected, live_pages=live_pages,
        questions=questions, state=state, weeks_after=weeks, before=before, after=after,
        weekly=weekly, note=note,
    )  # fmt: skip


def to_verify(connection: Connection) -> list[UUID]:
    """Brands with a live pattern whose task is Done: the weekly job checks them."""
    return [b for (b,) in connection.execute(
        "select distinct p.brand_id from pb_templates p join tasks t on t.id = p.task_id "
        "where p.detected_at is not null and t.status = 'done'"
    )]  # fmt: skip


def verify(connection: Connection, brand_id: UUID) -> int:
    """The weekly job: a confirmed pattern whose questions are mentioned more often after its
    first page was found, with the bands apart, is Verified (BR-34: only the system sets it)."""
    done = connection.execute(
        "select p.id, p.task_id from pb_templates p join tasks t on t.id = p.task_id "
        "where p.brand_id = %s and p.detected_at is not null and t.status = 'done'",
        (brand_id,),
    ).fetchall()
    verified = 0
    for template_id, task_id in done:
        if observation(connection, brand_id, template_id).state != "higher_after":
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


# The API -------------------------------------------------------------------------------------

router = APIRouter(prefix="/api/brands/{brand_id}/page-builder", tags=["page-builder"])


@router.get("/templates/{template_id}/measure", operation_id="getPatternMeasure",
            responses=responses(401, 402, 403, 404))  # fmt: skip
def get_measure(
    template_id: UUID, brand: OwnBrand, user: CurrentUser, connection: Database
) -> PatternObservation:
    limits(connection, user).require("page_builder")
    # Every plan with the Page Builder shows its full history, so no week is left out (D-139).
    return observation(connection, brand.id, template_id)


class PatternConfirmed(BaseModel):
    task_id: UUID
    status: str


@router.post("/templates/{template_id}/confirm-applied", operation_id="confirmPatternApplied",
             responses=responses(401, 402, 403, 404, 409))  # fmt: skip
def confirm_applied(
    template_id: UUID, brand: OwnBrand, user: CurrentUser, connection: Database
) -> PatternConfirmed:
    """The owner confirms the pages are live: the pattern's task is Done. Never Verified."""
    limits(connection, user).require("page_builder")
    row = connection.execute(
        "select p.detected_at, p.task_id, t.status from pb_templates p "
        "join tasks t on t.id = p.task_id where p.brand_id = %s and p.id = %s",
        (brand.id, template_id),
    ).fetchone()
    if row is None:
        raise problem(404, "template_not_found", "We can't find this template.")
    detected, task_id, status = row
    if detected is None:
        raise problem(409, "not_live_yet", "We have not seen these pages on your site yet.")
    with connection.transaction():
        moved = connection.execute(
            "update tasks set status = 'done' where id = %s and brand_id = %s "
            "and status in ('open', 'in_progress') returning id",
            (task_id, brand.id),
        ).fetchone()
        if moved:
            connection.execute(
                "insert into task_events (brand_id, task_id, from_status, to_status, actor) "
                "values (%s, %s, %s, 'done', 'user')",
                (brand.id, task_id, status),
            )
            status = "done"
    return PatternConfirmed(task_id=task_id, status=status)
