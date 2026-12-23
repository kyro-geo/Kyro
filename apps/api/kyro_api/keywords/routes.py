"""API-32: keyword tables on the Competitors page, and Optimize from a keyword row (FR-3.6,
FR-3.7, FR-3.8, FT-79, D-095)."""

from dataclasses import replace
from datetime import UTC, datetime
from typing import Annotated, Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from kyro_api.auth import CurrentUser
from kyro_api.brands import Input, OwnBrand, limits
from kyro_api.db import Database, user_transaction
from kyro_api.errors import problem, responses
from kyro_api.keywords import store
from kyro_api.settings import Settings, get_settings
from kyro_api.text import fold
from kyro_api.topic_gaps import Routed

router = APIRouter(prefix="/api/brands/{brand_id}", tags=["competitors"])
SettingsDep = Annotated[Settings, Depends(get_settings)]

ROWS = "keyword_rows"
State = Literal[
    "ready",  # Rows, possibly none.
    "provider_off",  # The keyword provider is not switched on: the section is hidden.
    "country_not_covered",  # No location chosen for the brand's country (D-095).
    "not_fetched",  # Waiting for the first weekly fetch.
    "connect_search_console",  # Improvement needs the customer's own Search Console.
]


class KeywordRow(BaseModel):
    keyword: str
    volume: int | None  # Monthly searches, a DataForSEO estimate. None: not available.
    intent: str | None
    competitor: str | None
    their_position: int | None
    our_position: float | None  # Search Console average, weighted by impressions.
    url: str | None
    task_id: str | None
    status: str | None


class Keywords(BaseModel):
    kind: store.Kind
    state: State
    rows: list[KeywordRow]
    total: int  # Rows that match before the plan limit.
    plan_limit: int | None  # keyword_rows on this plan; None: no limit.
    locked: int  # Matching rows the plan does not show (lock state, never hidden silently).
    source: str  # Shown under the table: where the numbers come from.
    estimate: bool  # True: DataForSEO estimates, labelled "estimate".
    data_as_of: datetime | None


_SOURCES = {
    "opportunity": "Estimate from DataForSEO. Data cached for 7 days.",
    "improvement": "Positions from your Search Console, last 28 days. Volume: estimate from "
    "DataForSEO where available.",
}


def _key(kind: str, keyword: str) -> str:
    return f"keyword:{kind}:{fold(keyword)[:150]}"


@router.get("/keywords", operation_id="getKeywords", responses=responses(401, 402, 403, 404))
def get_keywords(
    brand: OwnBrand,
    user: CurrentUser,
    connection: Database,
    settings: SettingsDep,
    kind: Annotated[store.Kind, Query()] = "opportunity",
    top: Annotated[int | None, Query(ge=1, le=1000)] = None,
    q: Annotated[str, Query(max_length=100)] = "",
) -> Keywords:
    rights = limits(connection, user)
    rights.require_room(ROWS, 0, 1, code="plan_required")  # Free: no keyword rows (FR-3.6).
    limit = rights.limit(ROWS)
    now = datetime.now(UTC)
    with user_transaction(connection, user):
        country = connection.execute(
            "select country from brands where id = %s", (brand.id,)
        ).fetchone()
        fetched = connection.execute(
            "select max(fetched_at) filter (where status = 'succeeded'), count(*) "
            "from keyword_fetches where brand_id = %s",
            (brand.id,),
        ).fetchone()
        gsc = connection.execute(
            "select imported_through from google_connections where brand_id = %s "
            "and provider = 'gsc' and status = 'active'",
            (brand.id,),
        ).fetchone()
        state: State = "ready"
        as_of: datetime | None = fetched[0] if fetched else None
        rows: list[store.Row] = []
        if kind == "opportunity":
            if not settings.dataforseo_enabled:
                state = "provider_off"
            elif (country[0] if country else None) not in store.LOCATIONS:
                state = "country_not_covered"
            elif not fetched or not fetched[1]:
                state = "not_fetched"
            else:
                rows = store.opportunities(connection, brand.id)
        elif gsc is None:
            state = "connect_search_console"
        else:
            rows = store.improvement(connection, brand.id, now)
            if not settings.dataforseo_enabled:  # Hide estimates of a provider that is off.
                rows = [replace(r, volume=None) for r in rows]
            as_of = datetime.combine(gsc[0], datetime.min.time(), UTC) if gsc[0] else None
        rows = store.matching(rows, q)
        total = len(rows)
        if top is not None:
            rows = rows[:top]
        shown = rows if limit is None else rows[:limit]
        tasks = dict(
            (key, (str(task), status))
            for key, task, status in connection.execute(
                "select dedupe_key, id, status from tasks where brand_id = %s "
                "and dedupe_key = any(%s)",
                (brand.id, [_key(kind, r.keyword) for r in shown]),
            ).fetchall()
        )
    return Keywords(
        kind=kind,
        state=state,
        rows=[
            KeywordRow(
                keyword=r.keyword,
                volume=r.volume,
                intent=r.intent,
                competitor=r.competitor,
                their_position=r.their_position,
                our_position=r.our_position,
                url=r.url,
                task_id=tasks.get(_key(kind, r.keyword), (None, None))[0],
                status=tasks.get(_key(kind, r.keyword), (None, None))[1],
            )
            for r in shown
        ],
        total=total,
        plan_limit=limit,
        locked=len(rows) - len(shown),
        source=_SOURCES[kind],
        estimate=kind == "opportunity" or settings.dataforseo_enabled,
        data_as_of=as_of if state == "ready" else None,
    )


class OptimizeKeyword(Input):
    kind: store.Kind
    keyword: str = Field(min_length=1, max_length=200)


@router.post(
    "/keywords/optimize", operation_id="optimizeKeyword", responses=responses(401, 402, 403, 404)
)
def optimize_keyword(
    body: OptimizeKeyword, brand: OwnBrand, user: CurrentUser, connection: Database
) -> Routed:
    """FR-3.8: a keyword the brand does not rank for goes to Blog Writer; a weak query goes to
    Improve Pages for the page Search Console names. Only keywords in the table can be sent, and
    repeating it returns the same task."""
    limits(connection, user).require_room(ROWS, 0, 1, code="plan_required")
    now = datetime.now(UTC)
    with connection.transaction():
        if body.kind == "opportunity":
            found = [r for r in store.opportunities(connection, brand.id)
                     if fold(r.keyword) == fold(body.keyword)]  # fmt: skip
        else:
            found = [r for r in store.improvement(connection, brand.id, now)
                     if fold(r.keyword) == fold(body.keyword)]  # fmt: skip
        if not found:
            raise problem(404, "keyword_not_found", "This keyword is not in the table any more.")
        row = found[0]
        if body.kind == "opportunity":
            module, why = (
                "blog_writer",
                [
                    f"{row.competitor} ranks #{row.their_position} on Google for it (estimate from "
                    "DataForSEO); your site does not rank for it."
                ],
            )
            page = None
        else:
            module, why = (
                "improve_pages",
                [
                    f"Your page ranks at position {row.our_position} on average for it in Search "
                    "Console (last 28 days)."
                ],
            )
            page = connection.execute(
                "select id from pages where brand_id = %s and competitor_id is null "
                "and url = %s and gone_at is null",
                (brand.id, row.url),
            ).fetchone()
        created = connection.execute(
            """
            insert into tasks (brand_id, module, source, title, target_url, page_id, priority,
                               status, why, dedupe_key)
            values (%s, %s, 'keyword', %s, %s, %s, 'medium', 'in_progress', %s, %s)
            on conflict (brand_id, dedupe_key) do update set dismissed_at = null
            returning id, status, xmax = 0
            """,
            (brand.id, module, row.keyword, row.url, page[0] if page else None, Jsonb(why),
             _key(body.kind, row.keyword)),
        ).fetchone()  # fmt: skip
        assert created is not None  # noqa: S101
        task_id, status, new = created
        if new:
            connection.execute(
                "insert into task_events (brand_id, task_id, from_status, to_status, actor) "
                "values (%s, %s, null, 'in_progress', 'user')",
                (brand.id, task_id),
            )
    target = (
        f"/blog-writer?topic={quote(row.keyword)}&task={task_id}"
        if module == "blog_writer"
        else f"/improve?task={task_id}"
    )
    return Routed(task_id=task_id, status=status, module=module, target=target)
