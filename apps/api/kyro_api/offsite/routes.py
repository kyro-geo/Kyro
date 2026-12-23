"""The Off-Site screen's read routes and statuses (FR-7.1, FR-7.5, BR-15, BR-34, BR-38, D-090).

Kyro never submits, posts or sends anything here: a status is what the owner says they did, and
only a later measurement verifies it (BR-34).
"""

from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Path
from psycopg.types.json import Jsonb
from pydantic import BaseModel

from kyro_api.auth import CurrentUser
from kyro_api.brands import Input, OwnBrand, limits
from kyro_api.db import Database, user_transaction
from kyro_api.errors import problem, responses
from kyro_api.offsite import answers
from kyro_api.offsite.gaps import Gap, gaps

router = APIRouter(prefix="/api/brands/{brand_id}/offsite", tags=["offsite"])
Status = Literal["open", "in_progress", "done", "verified"]
GapKind = Literal["directory", "review", "media", "video"]
SourceKey = Annotated[str, Path(min_length=3, max_length=253, pattern=r"^[a-z0-9.-]+$")]
MAX_QUESTIONS = 5


def gap_key(source: str) -> str:
    return f"offsite:gap:{source}"


class GapRow(BaseModel):
    source: str  # The domain.
    kind: GapKind | None  # None on a row that is not a gap this week.
    example_url: str
    example_title: str | None
    cited_for: list[str]  # At most 3 names.
    prompts_affected: int
    questions: list[str]  # At most 5, to show "why this source".
    engines: list[str]
    priority: Literal["high", "medium", "low"]
    status: Status
    task_id: UUID | None
    current: bool  # False: tracked by the owner, but not a gap in the latest week.


class CitationGaps(BaseModel):
    week: date | None  # The week of answers read; None before the first answers.
    tracked_answers: int  # Answers in that week.
    rows: list[GapRow]
    shown_limit: int | None  # Free shows the top few (FR-7.4); None shows all.
    more_locked: int  # Gaps that the plan does not show.
    required_plan: str | None
    data_as_of: datetime | None


Task = tuple[UUID, Status, str | None]  # Its id, status and the page it was about.


def _tasks(connection: Database, brand_id: UUID) -> dict[str, Task]:
    rows = connection.execute(
        "select dedupe_key, id, status, target_url from tasks where brand_id = %s "
        "and module = 'off_site' and source = 'citation_gap' and dismissed_at is null",
        (brand_id,),
    ).fetchall()
    return {key.removeprefix("offsite:gap:"): (t, status, url) for key, t, status, url in rows}


def _past(source: str, task: Task) -> GapRow:
    return GapRow(
        source=source, kind=None, example_url=task[2] or f"https://{source}/", example_title=None,
        cited_for=[], prompts_affected=0, questions=[], engines=[], priority="low",
        status=task[1], task_id=task[0], current=False,
    )  # fmt: skip


def _row(gap: Gap, task: Task | None) -> GapRow:
    return GapRow(
        source=gap.key, kind=gap.kind, example_url=gap.example_url,
        example_title=gap.example_title, cited_for=list(gap.cited_for[:3]),
        prompts_affected=len(gap.prompt_ids), questions=list(gap.questions[:MAX_QUESTIONS]),
        engines=list(gap.engines), priority=gap.priority,
        status=task[1] if task else "open", task_id=task[0] if task else None, current=True,
    )  # fmt: skip


def current_gaps(
    connection: Database, user: UUID, brand_id: UUID
) -> tuple[answers.Window, list[Gap]]:
    with user_transaction(connection, user):
        window = answers.load(connection, brand_id)
    return window, gaps(window)


@router.get("/gaps", operation_id="getCitationGaps", responses=responses(401, 403, 404))
def get_citation_gaps(brand: OwnBrand, user: CurrentUser, connection: Database) -> CitationGaps:
    """FR-7.1: every row traces to stored citations of the latest week. Free sees the top 3."""
    rights = limits(connection, user)
    window, found = current_gaps(connection, user, brand.id)
    with user_transaction(connection, user):
        tasks = _tasks(connection, brand.id)
    shown = rights.limit("offsite_gaps_shown")
    visible = found if shown is None else found[:shown]
    rows = [_row(g, tasks.get(g.key)) for g in visible]
    if shown is None:
        # Sources the owner acted on that are not gaps this week stay visible, so a listing that
        # worked does not vanish without a word.
        keys = {g.key for g in found}
        rows += [_past(source, task) for source, task in sorted(tasks.items())
                 if source not in keys and task[1] != "open"]  # fmt: skip
    more = len(found) - len(visible)
    bigger = next((p for p in rights.catalog if p.rank > rights.plan.rank
                   and p.limits.get("offsite_gaps_shown", 0) is None), None)  # fmt: skip
    return CitationGaps(
        week=window.weeks[0] if window.weeks else None, tracked_answers=len(window.latest),
        rows=rows, shown_limit=shown, more_locked=more,
        required_plan=bigger.id if more and bigger else None, data_as_of=window.data_as_of,
    )  # fmt: skip


class GapStatus(Input):
    status: Literal["open", "in_progress", "done"]  # Only a measurement verifies (BR-34).


@router.put(
    "/gaps/{source}/status",
    operation_id="setCitationGapStatus",
    responses=responses(401, 403, 404, 409),
)
def set_citation_gap_status(
    body: GapStatus, brand: OwnBrand, user: CurrentUser, connection: Database, source: SourceKey
) -> GapRow:
    """Mark as submitted (In progress) or listed (Done), or undo it (FR-7.1, UC-29). Kyro does
    not submit anything."""
    rights = limits(connection, user)
    _, found = current_gaps(connection, user, brand.id)
    shown = rights.limit("offsite_gaps_shown")
    gap = next((g for g in (found if shown is None else found[:shown]) if g.key == source), None)
    with user_transaction(connection, user):
        existing = _tasks(connection, brand.id).get(source)
    if gap is None and existing is None:
        raise problem(404, "gap_not_found", "This source is not a citation gap this week.")
    with connection.transaction():
        if existing is None:
            assert gap is not None  # noqa: S101
            names = ", ".join(gap.cited_for[:3])
            why = [f"Cited in {len(gap.prompt_ids)} of your tracked questions for {names}, "
                   "and not for you", f"Engines: {', '.join(gap.engines)}"]  # fmt: skip
            verb = "Reach out to" if gap.kind in ("media", "video") else "Get listed on"
            row = connection.execute(
                "insert into tasks (brand_id, module, source, title, target_url, priority, why, "
                "dedupe_key) values (%s, 'off_site', 'citation_gap', %s, %s, %s, %s, %s) "
                "on conflict (brand_id, dedupe_key) do update set dismissed_at = null "
                "returning id, status",
                (brand.id, f"{verb} {source}", gap.example_url, gap.priority, Jsonb(why),
                 gap_key(source)),
            ).fetchone()  # fmt: skip
            assert row is not None  # noqa: S101
            task_id, status = row
        else:
            task_id, status = existing[0], existing[1]
        locked = connection.execute(
            "select status from tasks where id = %s for update", (task_id,)
        ).fetchone()
        status = locked[0] if locked else status
        if status == "verified":
            raise problem(409, "already_verified", "A later measurement verified this action.")
        if status != body.status:
            connection.execute("update tasks set status = %s where id = %s", (body.status, task_id))
            connection.execute(
                "insert into task_events (brand_id, task_id, from_status, to_status, actor) "
                "values (%s, %s, %s, %s, 'user')",
                (brand.id, task_id, status, body.status),
            )
    task = (task_id, body.status, existing[2] if existing else None)
    return _past(source, task) if gap is None else _row(gap, task)
