"""Stage 9 of Improve Pages: is the change live, and what was observed after it (FR-4.9, FR-4.13,
BR-27, BR-34, BR-45, API-36, D-066).

After every crawl of the brand's own site, each exported change set that is not yet live is
checked against the page as crawled: when every accepted final text is on the page (and every
deleted text is gone), the change is "Applied detected". The owner confirms it, which sets the
task to Done. Verified is never set here (BR-34: the held-out verdict, Phase 7).

The Measure tab then compares the weekly mention rate of the change's question panel before and
after the live week, with 95% Wilson bands. It waits for two full weekly snapshots after the live
week, says "No visible change yet" while the bands overlap, and never claims a cause: it is an
observation after the owner published.
"""

import re
import unicodedata
from datetime import date, datetime, timedelta
from typing import Any, Literal
from uuid import UUID

import psycopg
from fastapi import APIRouter
from pydantic import BaseModel

from kyro_api.auth import CurrentUser
from kyro_api.brands import OwnBrand, limits
from kyro_api.db import Database
from kyro_api.errors import problem, responses
from kyro_api.measure.score import wilson
from kyro_api.measure.stats import Band, overlaps

Connection = psycopg.Connection[Any]
WEEKS_AFTER = 2  # Full weekly snapshots after the live week before an observation (FR-4.9).
WEEKS_BEFORE = 4  # Weeks before the live week that make the "before" rate.
GSC_DAYS = 28  # Search Console days compared on each side of the live date.


def _normal(text: str) -> str:
    folded = unicodedata.normalize("NFKC", text).casefold()
    return " ".join(re.sub("[\u2018\u2019\u201c\u201d]", "'", folded).split())


def is_live(page_text: str, edits: list[tuple[str, str]]) -> bool:
    """Every final text is on the page, and the original of every deletion is gone."""
    page = _normal(page_text)
    if not edits:
        return False
    for original, final in edits:
        if final.strip():
            if _normal(final) not in page:
                return False
        elif _normal(original) in page:
            return False
    return True


def detect(connection: Connection, brand_id: UUID) -> int:
    """Marks the brand's exported change sets whose text is now on the page. Returns how many."""
    found = 0
    sets = connection.execute(
        "select c.id, coalesce(p.text, '') from change_sets c join pages p on p.id = c.page_id "
        "where c.brand_id = %s and c.exported_at is not null and c.detected_live_at is null "
        "and p.gone_at is null",
        (brand_id,),
    ).fetchall()
    for change_id, page_text in sets:
        rows = connection.execute(
            "select original, final_text, question from edits where change_set_id = %s",
            (change_id,),
        ).fetchall()
        # An FAQ pair is live only with its question on the page as well (D-067).
        edits = [(o, f or "") for o, f, _ in rows] + [("", q) for _, _, q in rows if q]
        if is_live(page_text, edits):
            found += connection.execute(
                "update change_sets set detected_live_at = now() "
                "where id = %s and detected_live_at is null",
                (change_id,),
            ).rowcount
    return found


# The Measure tab -----------------------------------------------------------------------------

State = Literal["not_live", "waiting", "no_visible_change", "higher_after", "lower_after"]


class Rate(BaseModel):
    weeks: int  # Weekly snapshots pooled.
    answers: int
    mentioned: int
    rate: float | None
    low: float | None
    high: float | None


class WeekPoint(BaseModel):
    week: date
    answers: int
    mentioned: int


class SearchConsole(BaseModel):
    connected: bool
    days_before: int
    days_after: int
    clicks_before: int | None
    clicks_after: int | None
    impressions_before: int | None
    impressions_after: int | None
    data_as_of: date | None


class Measure(BaseModel):
    change_set_id: UUID
    detected_live_at: datetime | None
    questions: list[str]
    state: State
    weeks_after: int  # Full weekly snapshots since the live week.
    before: Rate
    after: Rate
    weekly: list[WeekPoint]  # The panel's first runs, every engine, oldest first.
    search_console: SearchConsole
    note: str  # Plain words for the tab; never a cause.
    # FR-8.4: the latest held-out verdict from Results, when the weekly job has stored one.
    verdict: str | None = None
    verdict_week: date | None = None


def _rate(points: list[WeekPoint]) -> Rate:
    answers = sum(p.answers for p in points)
    mentioned = sum(p.mentioned for p in points)
    if not answers:
        return Rate(weeks=len(points), answers=0, mentioned=0, rate=None, low=None, high=None)
    low, high = wilson(mentioned, answers)
    return Rate(weeks=len(points), answers=answers, mentioned=mentioned,
                rate=round(mentioned / answers, 4), low=round(low, 4),
                high=round(high, 4))  # fmt: skip


def _week_of(moment: datetime) -> date:
    day = moment.date()
    return day - timedelta(days=day.weekday())


def observe(
    weekly: list[WeekPoint],
    live: datetime,
    *,
    until: date | None = None,
    max_after: int | None = None,
) -> tuple[State, str, Rate, Rate, int]:
    """Before and after the live week, with 95% Wilson bands: the state, its plain note, the two
    rates and how many full weeks there are after. Never a cause (BR-27). `until` leaves out
    that week and later ones (the week not ended yet); `max_after` fixes the after window, so a
    result that sets a status is not tested again every week until noise crosses the bands."""
    live_week = _week_of(live)
    before = _rate([p for p in weekly if p.week < live_week][-WEEKS_BEFORE:])
    after_points = [p for p in weekly if p.week > live_week and (until is None or p.week < until)]
    after_points = after_points[:max_after] if max_after is not None else after_points
    after = _rate(after_points)
    if len(after_points) < WEEKS_AFTER or after.rate is None or before.rate is None:
        state: State = "waiting"
        note = "Waiting for enough weekly snapshots: two full weeks after the change went live."
    else:
        then = Band(before.rate, before.low or 0, before.high or 0)
        now = Band(after.rate, after.low or 0, after.high or 0)
        if overlaps(then, now):
            state, note = "no_visible_change", "No visible change yet: the bands overlap."
        else:
            higher = now.value > then.value
            state = "higher_after" if higher else "lower_after"
            note = (f"Observed after you published: mentioned {'more' if higher else 'less'} "
                    "often than before. This is an observation, not proof of cause; Results "
                    "compares it with pages you left unchanged.")  # fmt: skip
    return state, note, before, after, len(after_points)


def measure(connection: Connection, brand_id: UUID, change_set_id: UUID) -> Measure:
    row = connection.execute(
        "select c.detected_live_at, c.prompt_panel, p.url from change_sets c "
        "left join pages p on p.id = c.page_id where c.brand_id = %s and c.id = %s",
        (brand_id, change_set_id),
    ).fetchone()
    if row is None:
        raise problem(404, "change_set_not_found", "We can't find this change set.")
    live, panel, url = row
    questions = [q for q in panel if isinstance(q, str)][:200]
    # A question that was not asked before the change has nothing to compare with: its answers
    # would move the rate after the change without any real change.
    since = _week_of(live) if live else None
    weekly = [
        WeekPoint(week=w, answers=a, mentioned=m)
        for w, a, m in connection.execute(
            "select r.week, count(*), count(*) filter (where exists (select from mentions m "
            "where m.run_id = r.id and m.is_own)) from probe_runs r "
            "join prompts q on q.id = r.prompt_id where r.brand_id = %s and q.text = any(%s) "
            "and r.spot_check_id is null and r.run_no = 1 and r.status = 'succeeded' "
            "and r.parsed_at is not null and (%s::date is null or exists (select from "
            "probe_runs b where b.prompt_id = r.prompt_id and b.week < %s and b.run_no = 1 "
            "and b.spot_check_id is null and b.status = 'succeeded')) "
            "group by r.week order by r.week",
            (brand_id, questions, since, since),
        )
    ]
    gsc = _search_console(connection, brand_id, url, live)
    if live is None:
        empty = _rate([])
        return Measure(change_set_id=change_set_id, detected_live_at=None, questions=questions,
                       state="not_live", weeks_after=0, before=_rate(weekly[-WEEKS_BEFORE:]),
                       after=empty, weekly=weekly, search_console=gsc,
                       note="Not live yet. We check your page after every crawl.")  # fmt: skip
    state, note, before, after, weeks_after = observe(weekly, live)
    stored = connection.execute(
        "select verdict, week from verdicts where change_set_id = %s order by week desc limit 1",
        (change_set_id,),
    ).fetchone()
    return Measure(change_set_id=change_set_id, detected_live_at=live, questions=questions,
                   state=state, weeks_after=weeks_after, before=before, after=after,
                   weekly=weekly, search_console=gsc, note=note,
                   verdict=stored[0] if stored else None,
                   verdict_week=stored[1] if stored else None)  # fmt: skip


def _search_console(
    connection: Connection, brand_id: UUID, url: str | None, live: datetime | None
) -> SearchConsole:
    status = connection.execute(
        "select imported_through from google_connections where brand_id = %s "
        "and provider = 'gsc' and status = 'active'",
        (brand_id,),
    ).fetchone()
    blank = SearchConsole(connected=status is not None, days_before=0, days_after=0,
                          clicks_before=None, clicks_after=None, impressions_before=None,
                          impressions_after=None,
                          data_as_of=status[0] if status else None)  # fmt: skip
    if status is None or live is None or url is None or status[0] is None:
        return blank
    day, through = live.date(), status[0]
    found = connection.execute(
        "select coalesce(sum(clicks) filter (where date < %(day)s), 0), "
        "coalesce(sum(impressions) filter (where date < %(day)s), 0), "
        "coalesce(sum(clicks) filter (where date > %(day)s), 0), "
        "coalesce(sum(impressions) filter (where date > %(day)s), 0) "
        "from gsc_metrics where brand_id = %(brand)s and page = %(url)s "
        "and date between %(start)s and %(end)s",
        {"day": day, "brand": brand_id, "url": url, "start": day - timedelta(days=GSC_DAYS),
         "end": min(through, day + timedelta(days=GSC_DAYS))},
    ).fetchone()  # fmt: skip
    assert found is not None  # noqa: S101
    after_days = max(0, (min(through, day + timedelta(days=GSC_DAYS)) - day).days)
    return SearchConsole(connected=True, days_before=GSC_DAYS, days_after=after_days,
                         clicks_before=found[0], impressions_before=found[1],
                         clicks_after=found[2] if after_days else None,
                         impressions_after=found[3] if after_days else None,
                         data_as_of=through)  # fmt: skip


HIDDEN = "The answers of this comparison are older than the history your plan shows."


def within_history(
    connection: Connection, user_id: UUID, weekly: list[WeekPoint]
) -> list[WeekPoint]:
    """The weeks that the plan shows (D-139). A comparison is counted with the server's rights, or
    its weeks before the change would go missing and turn a result into "waiting"."""
    shown = {week for (week,) in connection.execute(
        "select week from unnest(%s::date[]) week "
        "where week >= private.history_start(%s) - interval '6 days'",
        ([point.week for point in weekly], user_id),
    )}  # fmt: skip
    return [point for point in weekly if point.week in shown]


# The API -------------------------------------------------------------------------------------

router = APIRouter(prefix="/api/brands/{brand_id}", tags=["improve"])


@router.get("/change-sets/{change_set_id}/measure", operation_id="getChangeMeasure",
            responses=responses(401, 403, 404))  # fmt: skip
def get_measure(
    change_set_id: UUID, brand: OwnBrand, user: CurrentUser, connection: Database
) -> Measure:
    """API-36: the Measure tab of one change."""
    found = measure(connection, brand.id, change_set_id)
    weekly = within_history(connection, user, found.weekly)
    if weekly or not found.weekly:
        return found.model_copy(update={"weekly": weekly})
    search = found.search_console.model_copy(update={
        "clicks_before": None, "clicks_after": None, "impressions_before": None,
        "impressions_after": None})  # fmt: skip
    return found.model_copy(update={
        "weekly": [], "before": _rate([]), "after": _rate([]), "weeks_after": 0, "note": HIDDEN,
        "state": "waiting" if found.detected_live_at else "not_live", "search_console": search,
    })  # fmt: skip


class Confirmed(BaseModel):
    task_id: UUID
    status: Literal["done"]


@router.post("/change-sets/{change_set_id}/confirm-applied", operation_id="confirmApplied",
             responses=responses(401, 402, 403, 404, 409))  # fmt: skip
def confirm_applied(
    change_set_id: UUID, brand: OwnBrand, user: CurrentUser, connection: Database
) -> Confirmed:
    """The owner confirms the detected change: its task is Done (FR-4.13). Never Verified."""
    limits(connection, user).require("improve_fixes")
    row = connection.execute(
        "select c.detected_live_at, (select j.task_id from edits e join opt_jobs j "
        "on j.id = e.job_id where e.change_set_id = c.id limit 1) from change_sets c "
        "where c.brand_id = %s and c.id = %s",
        (brand.id, change_set_id),
    ).fetchone()
    if row is None or row[1] is None:
        raise problem(404, "change_set_not_found", "We can't find this change set.")
    if row[0] is None:
        raise problem(409, "not_live_yet", "We have not seen this change on your page yet.")
    connection.execute(
        "update tasks set status = 'done' where id = %s and brand_id = %s "
        "and status in ('open', 'in_progress')",
        (row[1], brand.id),
    )
    return Confirmed(task_id=row[1], status="done")
