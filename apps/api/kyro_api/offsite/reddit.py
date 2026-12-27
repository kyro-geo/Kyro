"""The Reddit panel: subreddits and threads AI answers cite, and their statuses (FR-7.3, FR-7.7,
FR-7.8, FT-72, FT-88, FT-89, BR-16, BR-34, BR-38, BR-39, D-090).

Read from stored citations only. Kyro never posts: "Mark as posted" records what the owner says
they did, with the comment link they paste, which Kyro never opens.
"""

from datetime import UTC, date, datetime
from typing import Annotated, Literal
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import APIRouter
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field, field_validator, model_validator

from kyro_api.auth import CurrentUser
from kyro_api.brands import Input, OwnBrand, limits
from kyro_api.db import Database, user_transaction
from kyro_api.errors import problem, responses
from kyro_api.offsite import answers
from kyro_api.offsite.sources import classify
from kyro_api.offsite.threads import Thread, communities, threads

router = APIRouter(prefix="/api/brands/{brand_id}/offsite", tags=["offsite"])
Status = Literal["open", "in_progress", "done", "verified"]
MAX_QUESTIONS = 5


def thread_key(path: str) -> str:
    return f"offsite:reddit:{path}"


class ThreadRow(BaseModel):
    key: str  # The thread's path, which the reply workspace and the status use.
    url: str
    title: str
    subreddit: str
    score: int  # 0 to 5, Algorithm 11.
    points: list[bool]  # Recent, 2+ engines, 3+ answers, 10%+ of answers, two weeks in a row.
    evidence: str  # "cited in x of |A| answers across e engines"
    engines: list[str]
    times_cited: int
    brand_mentioned: bool  # In an AI answer that cited the thread.
    questions: list[str]
    status: Status
    task_id: UUID | None
    comment_url: str | None  # The owner's own link to their comment, if they gave one.


class Subreddit(BaseModel):
    name: str
    citations: int
    threads: int


class RedditPanel(BaseModel):
    week: date | None
    tracked_answers: int
    subreddits: list[Subreddit]
    threads: list[ThreadRow]
    more_locked: int  # Threads that a bigger plan shows.
    data_as_of: datetime | None


Task = tuple[UUID, Status, str | None]


def _tasks(connection: Database, brand_id: UUID) -> dict[str, Task]:
    rows = connection.execute(
        """
        select t.dedupe_key, t.id, t.status,
          (select e.detail ->> 'comment_url' from task_events e where e.task_id = t.id
           and e.detail ? 'comment_url' order by e.created_at desc limit 1)
        from tasks t where t.brand_id = %s and t.module = 'off_site'
          and t.source = 'reddit_thread' and t.dismissed_at is null
        """,
        (brand_id,),
    ).fetchall()
    return {key.removeprefix("offsite:reddit:"): (i, s, c) for key, i, s, c in rows}


def _row(thread: Thread, task: Task | None) -> ThreadRow:
    return ThreadRow(
        key=thread.key, url=thread.url, title=thread.title, subreddit=thread.subreddit,
        score=thread.score, points=list(thread.points), evidence=thread.evidence,
        engines=list(thread.engines), times_cited=thread.times_cited,
        brand_mentioned=thread.brand_mentioned, questions=list(thread.questions[:MAX_QUESTIONS]),
        status=task[1] if task else "open", task_id=task[0] if task else None,
        comment_url=task[2] if task else None,
    )  # fmt: skip


def cited_threads(
    connection: Database, user: UUID, brand_id: UUID
) -> tuple[answers.Window, list[Thread]]:
    with user_transaction(connection, user):
        window = answers.load(connection, brand_id)
    return window, threads(window, datetime.now(UTC))


@router.get("/reddit", operation_id="getRedditPanel", responses=responses(401, 403, 404))
def get_reddit_panel(brand: OwnBrand, user: CurrentUser, connection: Database) -> RedditPanel:
    """FR-7.3, FR-7.7: every row traces to stored citations; no Reddit request is made. Free sees
    the top 3, as for the citation gaps."""
    window, every = cited_threads(connection, user, brand.id)
    found = every[: limits(connection, user).limit("offsite_gaps_shown")]
    with user_transaction(connection, user):
        tasks = _tasks(connection, brand.id)
    return RedditPanel(
        week=window.weeks[0] if window.weeks else None, tracked_answers=len(window.latest),
        subreddits=[Subreddit(name=c.name, citations=c.citations, threads=c.threads)
                    for c in communities(found)],
        threads=[_row(t, tasks.get(t.key)) for t in found],
        more_locked=len(every) - len(found), data_as_of=window.data_as_of,
    )  # fmt: skip


class ThreadStatus(Input):
    thread: str = Field(min_length=10, max_length=300)
    status: Literal["open", "in_progress", "done"]  # Only a measurement verifies (BR-34).
    comment_url: Annotated[str, Field(max_length=500)] = ""

    @field_validator("comment_url")
    @classmethod
    def a_reddit_comment(cls, value: str) -> str:
        """Stored as text for the owner; Kyro never opens it."""
        if value and (not value.startswith("https://") or classify(value).kind != "reddit"):
            raise ValueError("Paste the link to your comment on the thread.")
        return value

    @model_validator(mode="after")
    def on_this_thread(self) -> "ThreadStatus":
        if self.comment_url and not urlsplit(self.comment_url).path.lower().startswith(
            self.thread.lower().rstrip("/")
        ):
            raise ValueError("Paste the link to your comment on this thread.")
        return self


@router.put(
    "/reddit/status", operation_id="setRedditThreadStatus", responses=responses(401, 403, 404, 409)
)
def set_thread_status(
    body: ThreadStatus, brand: OwnBrand, user: CurrentUser, connection: Database
) -> ThreadRow:
    """Mark as posted (In progress, FR-7.8), Done, or undo. Kyro never posts."""
    _, found = cited_threads(connection, user, brand.id)
    thread = next((t for t in found if t.key == body.thread), None)
    with user_transaction(connection, user):
        existing = _tasks(connection, brand.id).get(body.thread)
    if thread is None and existing is None:
        raise problem(404, "thread_not_found", "AI did not cite this thread in the latest week.")
    with connection.transaction():
        if existing is None:
            assert thread is not None  # noqa: S101
            why = [f"AI {thread.evidence}", f"Questions: {'; '.join(thread.questions[:3])}"]
            row = connection.execute(
                "insert into tasks (brand_id, module, source, title, target_url, priority, why, "
                "dedupe_key) values (%s, 'off_site', 'reddit_thread', %s, %s, %s, %s, %s) "
                "on conflict (brand_id, dedupe_key) do update set dismissed_at = null "
                "returning id",
                (brand.id, f"Reply on {thread.subreddit}: {thread.title}"[:300], thread.url,
                 "high" if thread.score >= 4 else "medium" if thread.score >= 2 else "low",
                 Jsonb(why), thread_key(thread.key)),
            ).fetchone()  # fmt: skip
            assert row is not None  # noqa: S101
            task_id = row[0]
        else:
            task_id = existing[0]
        locked = connection.execute(
            "select status from tasks where id = %s for update", (task_id,)
        ).fetchone()
        status = locked[0] if locked else "open"
        if status == "verified":
            raise problem(409, "already_verified", "A later measurement verified this action.")
        detail = {"comment_url": body.comment_url} if body.comment_url else {}
        if status != body.status or detail:
            connection.execute("update tasks set status = %s where id = %s", (body.status, task_id))
            connection.execute(
                "insert into task_events (brand_id, task_id, from_status, to_status, actor, "
                "detail) values (%s, %s, %s, %s, 'user', %s)",
                (brand.id, task_id, status, body.status, Jsonb(detail)),
            )
    comment = body.comment_url or (existing[2] if existing else None)
    if thread is None:
        # No longer cited: the owner can still undo or finish what they recorded.
        return _uncited(connection, body.thread, (task_id, body.status, comment))
    return _row(thread, (task_id, body.status, comment))


def _uncited(connection: Database, key: str, task: Task) -> ThreadRow:
    found = connection.execute(
        "select title, target_url from tasks where id = %s", (task[0],)
    ).fetchone()
    title, url = found if found else ("", "")
    subreddit = classify(url or "").subreddit or ""
    return ThreadRow(
        key=key, url=url or "", title=title.split(": ", 1)[-1], subreddit=subreddit, score=0,
        points=[False] * 5, evidence="not cited in the latest week", engines=[], times_cited=0,
        brand_mentioned=False, questions=[], status=task[1], task_id=task[0],
        comment_url=task[2],
    )  # fmt: skip
