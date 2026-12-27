"""Reviews: the review platforms AI cites, and the owner's status for each (FR-7.2, FR-7.5,
FT-42, BR-15, BR-34, BR-38, BR-39, D-090).

Platforms come only from review pages cited in the latest week of stored answers. Kyro never
asks customers for reviews itself: the owner sends the request it drafts.
"""

from dataclasses import dataclass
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
from kyro_api.offsite.sources import classify

router = APIRouter(prefix="/api/brands/{brand_id}/offsite", tags=["offsite"])
Status = Literal["open", "in_progress", "done", "verified"]
PlatformKey = Annotated[str, Path(min_length=3, max_length=253, pattern=r"^[a-z0-9.-]+$")]
GOOGLE = "google-business-profile"
# Several addresses are one platform; the rest are named by their domain.
GROUPS = {"g.page": GOOGLE, "maps.app.goo.gl": GOOGLE, "maps.google.com": GOOGLE,
           "google.com": GOOGLE, "google.com.pk": GOOGLE}  # fmt: skip
NAMES = {GOOGLE: "Google Business Profile", "trustpilot.com": "Trustpilot",
         "tripadvisor.com": "Tripadvisor", "yelp.com": "Yelp", "glassdoor.com": "Glassdoor",
         "sitejabber.com": "Sitejabber", "marham.pk": "Marham", "oladoc.com": "oladoc"}  # fmt: skip
# Where the owner's review link may point. Only Maps paths of google.com: not its redirects.
DOMAINS = {GOOGLE: ("g.page", "maps.app.goo.gl", "maps.google.com", "google.com/maps",
                    "google.com.pk/maps")}  # fmt: skip


def review_key(platform: str) -> str:
    return f"offsite:review:{platform}"


@dataclass(frozen=True)
class Platform:
    key: str
    name: str
    example_url: str
    cited_in: int  # Latest-week answers citing one of its pages.
    tracked_answers: int
    with_brand: int  # Of those, answers that name the brand.
    engines: tuple[str, ...]

    @property
    def domains(self) -> tuple[str, ...]:
        return DOMAINS.get(self.key, (self.key,))


def platforms(window: answers.Window) -> list[Platform]:
    latest = window.latest
    found: dict[str, list[tuple[answers.Answer, str]]] = {}
    for answer in latest:
        seen: set[str] = set()
        for citation in answer.citations:
            cited = classify(citation.url)
            if cited.kind != "review":
                continue
            key = GROUPS.get(cited.key, cited.key)
            if key not in seen:
                seen.add(key)
                found.setdefault(key, []).append((answer, citation.url))
    rows = [
        Platform(key=key, name=NAMES.get(key, key), example_url=hits[0][1], cited_in=len(hits),
                 tracked_answers=len(latest), with_brand=sum(a.names_brand for a, _ in hits),
                 engines=tuple(sorted({a.engine for a, _ in hits})))
        for key, hits in found.items()
    ]  # fmt: skip
    rows.sort(key=lambda p: (-p.cited_in, p.key))
    return rows


class ReviewRow(BaseModel):
    platform: str
    name: str
    example_url: str
    why: str  # "cited in 5 of 50 answers"
    cited_in: int
    with_brand: int
    engines: list[str]
    status: Status  # Shown as Not started, Requested, Done, Verified.
    task_id: UUID | None
    current: bool


class Reviews(BaseModel):
    week: date | None
    tracked_answers: int
    rows: list[ReviewRow]
    more_locked: int  # Platforms that a bigger plan shows.
    data_as_of: datetime | None


Task = tuple[UUID, Status, str | None, str]


def _tasks(connection: Database, brand_id: UUID) -> dict[str, Task]:
    rows = connection.execute(
        "select dedupe_key, id, status, target_url, title from tasks where brand_id = %s "
        "and module = 'off_site' and source = 'review' and dismissed_at is null",
        (brand_id,),
    ).fetchall()
    return {k.removeprefix("offsite:review:"): (i, s, u, t) for k, i, s, u, t in rows}


def _row(p: Platform, task: Task | None) -> ReviewRow:
    return ReviewRow(
        platform=p.key, name=p.name, example_url=p.example_url,
        why=f"cited in {p.cited_in} of {p.tracked_answers} answers", cited_in=p.cited_in,
        with_brand=p.with_brand, engines=list(p.engines),
        status=task[1] if task else "open", task_id=task[0] if task else None, current=True,
    )  # fmt: skip


def _past(key: str, task: Task) -> ReviewRow:
    return ReviewRow(
        platform=key, name=NAMES.get(key, key), example_url=task[2] or "",
        why="not cited in the latest week", cited_in=0, with_brand=0, engines=[],
        status=task[1], task_id=task[0], current=False,
    )  # fmt: skip


def cited_platforms(
    connection: Database, user: UUID, brand_id: UUID
) -> tuple[answers.Window, list[Platform]]:
    with user_transaction(connection, user):
        window = answers.load(connection, brand_id)
    return window, platforms(window)


@router.get("/reviews", operation_id="getReviewPlatforms", responses=responses(401, 403, 404))
def get_reviews(brand: OwnBrand, user: CurrentUser, connection: Database) -> Reviews:
    """FR-7.2: every platform traces to a cited review page. Free sees the top 3, as for the
    citation gaps."""
    window, every = cited_platforms(connection, user, brand.id)
    found = every[: limits(connection, user).limit("offsite_gaps_shown")]
    with user_transaction(connection, user):
        tasks = _tasks(connection, brand.id)
    keys = {p.key for p in every}
    rows = [_row(p, tasks.get(p.key)) for p in found]
    rows += [_past(k, t) for k, t in sorted(tasks.items()) if k not in keys and t[1] != "open"]
    return Reviews(
        week=window.weeks[0] if window.weeks else None, tracked_answers=len(window.latest),
        rows=rows, more_locked=len(every) - len(found), data_as_of=window.data_as_of,
    )  # fmt: skip


class ReviewStatus(Input):
    status: Literal["open", "in_progress", "done"]  # Not started, Requested, Done (BR-34).


@router.put(
    "/reviews/{platform}/status",
    operation_id="setReviewStatus",
    responses=responses(401, 403, 404, 409),
)
def set_review_status(
    body: ReviewStatus,
    brand: OwnBrand,
    user: CurrentUser,
    connection: Database,
    platform: PlatformKey,
) -> ReviewRow:
    """The owner says they asked customers (Requested) or reviews arrived (Done)."""
    _, found = cited_platforms(connection, user, brand.id)
    cited = next((p for p in found if p.key == platform), None)
    with user_transaction(connection, user):
        existing = _tasks(connection, brand.id).get(platform)
    if cited is None and existing is None:
        raise problem(
            404, "platform_not_found", "AI did not cite this platform in the latest week."
        )
    with connection.transaction():
        if existing is None:
            assert cited is not None  # noqa: S101
            row = connection.execute(
                "insert into tasks (brand_id, module, source, title, target_url, priority, why, "
                "dedupe_key) values (%s, 'off_site', 'review', %s, %s, %s, %s, %s) "
                "on conflict (brand_id, dedupe_key) do update set dismissed_at = null "
                "returning id",
                (brand.id, f"Ask customers for honest reviews on {cited.name}", cited.example_url,
                 "medium" if cited.cited_in >= 2 else "low",
                 Jsonb([f"AI cites {cited.name}: {cited.cited_in} of {cited.tracked_answers} "
                        "answers"]), review_key(platform)),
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
        if status != body.status:
            connection.execute("update tasks set status = %s where id = %s", (body.status, task_id))
            connection.execute(
                "insert into task_events (brand_id, task_id, from_status, to_status, actor) "
                "values (%s, %s, %s, %s, 'user')",
                (brand.id, task_id, status, body.status),
            )
    task: Task = (task_id, body.status, existing[2] if existing else None, "")
    return _past(platform, task) if cited is None else _row(cited, task)
