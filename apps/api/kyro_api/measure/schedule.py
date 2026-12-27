"""When questions are asked: the weekly slices and the re-run rule (FR-2.8, Algorithm 4).

Each active question is asked once a week on each engine of the plan, on its own weekday in the
user's time zone (`day_of`), so about a seventh of the questions go out each day. A question
whose day has passed without a run this week (a new question, or a day the worker was down) is
asked at the next planning pass. One more run follows when the rule of `needs_rerun` says so;
it is stored and shown but never scored (D-044).

Every function here can run more than once: a run is unique per question, engine, week and run
number, so a second pass inserts nothing.
"""

from collections.abc import Iterable
from datetime import UTC, datetime
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

import psycopg
import structlog

from kyro_api.entitlements import Entitlements, load
from kyro_api.measure import registry, structured
from kyro_api.measure.run import STALE, week_of
from kyro_api.measure.stats import RERUN_WINDOW, day_of, needs_rerun
from kyro_api.settings import Settings

log = structlog.stdlib.get_logger(__name__)
Connection = psycopg.Connection[Any]
WEEKLY = "weekly_probing"


def usable_engines(connection: Connection, rights: Entitlements, settings: Settings) -> list[str]:
    """The plan's engines that this installation may and can ask: the terms were read (the
    engine row is enabled) and a key exists. In the plan's order. None without the key of the model
    that reads the answers: an answer nobody can read is not paid for (D-111)."""
    if not structured.can_read(settings):
        return []
    enabled = {row[0] for row in connection.execute("select id from engines where enabled")}
    return [
        engine
        for engine in rights.engines
        if engine in enabled and registry.has_key(engine, settings)
    ]


def _due(prompt_ids: Iterable[UUID], weekday: int) -> list[UUID]:
    """The questions whose weekday is today or already passed this week."""
    return [prompt_id for prompt_id in prompt_ids if day_of(prompt_id) <= weekday]


def plan_due(connection: Connection, settings: Settings, now: datetime | None = None) -> list[UUID]:
    """Insert this week's first run for every question that is due, and return the new runs to
    send. Only brands whose plan includes weekly probing (Free is measured once, FR-10.1)."""
    now = now or datetime.now(UTC)
    brands = connection.execute(
        """
        select b.id, b.user_id, p.timezone from brands b join profiles p on p.id = b.user_id
        where b.status = 'active' and b.archived_at is null
        order by b.created_at, b.id
        """
    ).fetchall()
    rights_of: dict[UUID, Entitlements] = {}
    to_send: list[UUID] = []
    for brand_id, user_id, timezone in brands:
        try:
            if user_id not in rights_of:
                rights_of[user_id] = load(connection, user_id, now=now)
            to_send += _plan_brand(
                connection, settings, brand_id, rights_of[user_id], timezone, now
            )
        except Exception:
            # One brand's problem must not stop every other brand's week.
            log.exception("planning_failed", brand_id=str(brand_id))
    return to_send


def _plan_brand(
    connection: Connection,
    settings: Settings,
    brand_id: UUID,
    rights: Entitlements,
    timezone: str,
    now: datetime,
) -> list[UUID]:
    if not rights.allows(WEEKLY):
        return []
    engines = usable_engines(connection, rights, settings)
    if not engines:
        return []
    week = week_of(now, timezone)
    weekday = now.astimezone(ZoneInfo(timezone)).weekday()
    prompts = [
        row[0]
        for row in connection.execute(
            "select id from prompts where brand_id = %s and status = 'active' "
            "and (weekly_from is null or weekly_from <= %s)",
            (brand_id, week),
        )
    ]
    created = connection.execute(
        """
        insert into probe_runs (brand_id, prompt_id, engine, week)
        select %s, prompt_id, engine, %s
        from unnest(%s::uuid[]) prompt_id cross join unnest(%s::text[]) engine
        on conflict (prompt_id, engine, week, run_no, spot_check_id) do nothing
        returning id
        """,
        (brand_id, week, _due(prompts, weekday), engines),
    ).fetchall()
    # Runs of this week still waiting long after they were sent: the send was lost (the queue
    # was down) or never made. Sent again; a run that is answered meanwhile is not asked twice.
    # Spot-check runs too: one counted against the plan must not stay unasked.
    lost = connection.execute(
        """
        update probe_runs set queued_at = now()
        where brand_id = %s and week = %s and status = 'queued'
          and queued_at < now() - %s::interval and engine = any(%s)
        returning id
        """,
        (brand_id, week, STALE, engines),
    ).fetchall()
    return [row[0] for row in created + lost]


def plan_rerun(connection: Connection, run_id: UUID, now: datetime | None = None) -> UUID | None:
    """After a weekly first run is read: insert one more run of the same question this week when
    the rule says so (FR-2.8), and return it to send. The rule looks at the question's first runs
    of earlier weeks only, so a re-run never feeds the rule that made it (D-044)."""
    row = connection.execute(
        """
        select r.brand_id, r.prompt_id, r.engine, r.week, b.user_id, pr.timezone,
               exists (select from mentions m where m.run_id = r.id and m.is_own) as named
        from probe_runs r
        join brands b on b.id = r.brand_id
        join prompts q on q.id = r.prompt_id
        join profiles pr on pr.id = b.user_id
        where r.id = %s and r.run_no = 1 and r.spot_check_id is null and r.parsed_at is not null
          and b.status = 'active' and b.archived_at is null and q.status = 'active'
        """,
        (run_id,),
    ).fetchone()
    if row is None:
        return None
    brand_id, prompt_id, engine, week, user_id, timezone, named = row
    now = now or datetime.now(UTC)
    rights = load(connection, user_id, now=now)
    # Only this week, on an engine still in the plan: a late retry of an old run adds nothing.
    if not rights.allows(WEEKLY) or engine not in rights.engines:
        return None
    if week != week_of(now, timezone):
        return None
    history = connection.execute(
        """
        select exists (select from mentions m where m.run_id = r.id and m.is_own)
        from probe_runs r
        where r.prompt_id = %s and r.engine = %s and r.week < %s and r.run_no = 1
          and r.spot_check_id is null and r.parsed_at is not null
        order by r.week desc limit %s
        """,
        (prompt_id, engine, week, RERUN_WINDOW - 1),
    ).fetchall()
    recent = [answer for (answer,) in reversed(history)]
    if not needs_rerun(now=named, recent=recent):
        return None
    inserted = connection.execute(
        """
        insert into probe_runs (brand_id, prompt_id, engine, week, run_no)
        values (%s, %s, %s, %s, 2)
        on conflict (prompt_id, engine, week, run_no, spot_check_id) do nothing
        returning id
        """,
        (brand_id, prompt_id, engine, week),
    ).fetchone()
    return inserted[0] if inserted else None
