"""Weekly held-out verdicts of live changes, and the Results screen (FR-8.8, FR-8.1, BR-27,
BR-34, BR-36, API-37, D-070, D-072).

Once a week has ended in the owner's time zone, every change set that went live in the last
`TEST_WEEKS` weeks gets a verdict for that week (`kyro_api.verdict.decide`):

- before: the `WEEKS_BEFORE` weeks before the live week; after: every full week after it. The
  live week itself is left out, because part of it is before the change;
- only weeks and engines in which both groups were answered count, so an engine that was down,
  or a week that was not measured, moves neither group;
- a later change set on the same page ends the test the week it is made: from then on the page
  is no longer "this change";
- a held-out page that gets its own change set stops being "unchanged" and is left out;
- T is the number of the brand's changes with at least 3 snapshots that week (Bonferroni).

A Helped verdict sets the change's task to Verified (BR-34); a later week that is no longer
Helped sets it back to Done. Nothing here calls a provider.
"""

from collections import defaultdict
from datetime import date, datetime, timedelta
from typing import Any, Literal
from uuid import UUID

import psycopg
from fastapi import APIRouter
from pydantic import BaseModel

from kyro_api.auth import CurrentUser
from kyro_api.brands import OwnBrand, limits
from kyro_api.db import Database
from kyro_api.errors import responses
from kyro_api.measure.run import current_week, week_of
from kyro_api.verdict import MIN_SNAPSHOTS, Question, Result, decide

Connection = psycopg.Connection[Any]
TEST_WEEKS = 8  # Weeks after the live week in which the verdict is still updated.
WEEKS_BEFORE = 4
FEATURE = "results"

_ANSWERS = """
select r.prompt_id, r.engine, r.week,
       exists (select from mentions m where m.run_id = r.id and m.is_own) as named
from probe_runs r
where r.brand_id = %s and r.prompt_id = any(%s) and r.week between %s and %s
  and r.run_no = 1 and r.spot_check_id is null and r.status = 'succeeded'
  and r.parsed_at is not null
"""


def _timezone(connection: Connection, brand_id: UUID) -> str:
    row = connection.execute(
        "select p.timezone from brands b join profiles p on p.id = b.user_id where b.id = %s",
        (brand_id,),
    ).fetchone()
    if row is None:
        raise LookupError("brand not found")
    return str(row[0])


def _measure(
    connection: Connection, brand_id: UUID, change: tuple[Any, ...], week: date, zone: str
) -> tuple[list[Question], list[Question] | None, int, list[str], date, date] | None:
    """The groups of one change for `week`, or None when its test is over or not begun."""
    change_id, page_id, live_at, created_at = change
    live_week = week_of(live_at, zone)
    if week <= live_week or week > live_week + timedelta(weeks=TEST_WEEKS):
        return None
    end = week
    later = connection.execute(
        "select min(coalesce(exported_at, created_at)) from change_sets where brand_id = %s "
        "and page_id = %s and id <> %s and created_at > %s",
        (brand_id, page_id, change_id, created_at),
    ).fetchone()
    if later and later[0] is not None:
        end = min(end, week_of(later[0], zone) - timedelta(weeks=1))
    groups = connection.execute(
        "select g.role, g.prompt_ids, g.page_id, exists (select from change_sets s "
        "where s.brand_id = g.brand_id and s.page_id = g.page_id and s.id <> g.change_set_id "
        "and s.created_at > %s) from holdout_groups g where g.change_set_id = %s",
        (created_at, change_id),
    ).fetchall()
    changed = [p for role, ids, _, _ in groups if role == "changed" for p in ids]
    held = [p for role, ids, _, touched in groups if role == "held_out" and not touched
            for p in ids]  # fmt: skip
    has_held = any(role == "held_out" for role, *_ in groups)
    start = live_week - timedelta(weeks=WEEKS_BEFORE)
    answers: dict[tuple[UUID, str, date], bool] = {
        (prompt, engine, w): named
        for prompt, engine, w, named in connection.execute(
            _ANSWERS, (brand_id, changed + held, start, max(end, start))
        )
    }
    sides = {"c": set(changed), "h": set(held)}
    cells: dict[str, set[tuple[str, date]]] = {
        side: {(e, w) for (p, e, w) in answers if p in ids} for side, ids in sides.items()
    }
    # Engine and week cells answered in both groups (or in the changed group, before and after
    # only): the same weeks and engines on both sides.
    both = cells["c"] & cells["h"] if has_held else cells["c"]
    before = {(e, w) for e, w in both if w < live_week}
    after = {(e, w) for e, w in both if live_week < w <= end}
    engines = sorted({e for e, _ in before} & {e for e, _ in after})
    before = {(e, w) for e, w in before if e in engines}
    after = {(e, w) for e, w in after if e in engines}

    def questions(ids: list[UUID]) -> list[Question]:
        out = []
        for prompt in dict.fromkeys(ids):
            b = [answers[prompt, e, w] for e, w in before if (prompt, e, w) in answers]
            a = [answers[prompt, e, w] for e, w in after if (prompt, e, w) in answers]
            out.append(Question(sum(b), len(b), sum(a), len(a)))
        return out

    snapshots = len({w for _, w in after})
    held_questions = questions(held) if has_held else None
    return questions(changed), held_questions, snapshots, engines, start, end


def compute_week(connection: Connection, brand_id: UUID, week: date) -> int:
    """Stores the verdict of every change under test in `week`. Safe to run again: the row of
    a change and week is replaced. Returns the number of verdicts written."""
    zone = _timezone(connection, brand_id)
    changes = connection.execute(
        "select id, page_id, detected_live_at, created_at from change_sets "
        "where brand_id = %s and detected_live_at is not null order by created_at",
        (brand_id,),
    ).fetchall()
    measured = {}
    for change in changes:
        found = _measure(connection, brand_id, change, week, zone)
        if found is not None:
            measured[change[0]] = found
    tests = max(1, sum(1 for m in measured.values() if m[2] >= MIN_SNAPSHOTS))
    latest = week == current_week(connection, brand_id) - timedelta(weeks=1)
    for change_id, (changed, held, snapshots, engines, start, end) in measured.items():
        result = decide(changed, held or [], snapshots=snapshots, tests=tests)
        if held is not None and result.evidence == "before_after":
            result = decide(changed, held, snapshots=snapshots, tests=tests)
        model_changed = bool(connection.execute(
            "select exists (select from model_markers where engine = any(%s) "
            "and changed_on between %s and %s)", (engines, start, end + timedelta(days=6)),
        ).fetchone()[0])  # type: ignore[index]  # fmt: skip
        _store(connection, brand_id, change_id, week, result, engines, model_changed, held)
        if latest:
            _set_status(connection, brand_id, change_id, result.verdict == "helped")
    return len(measured)


def _store(
    connection: Connection, brand_id: UUID, change_id: UUID, week: date, r: Result,
    engines: list[str], model_changed: bool, held: list[Question] | None,
) -> None:  # fmt: skip
    h = r.held if held is not None else None
    connection.execute(
        """
        insert into verdicts (brand_id, change_set_id, week, snapshots, tests, evidence, verdict,
          reason, changed_questions, changed_before_k, changed_before_n, changed_after_k,
          changed_after_n, held_questions, held_before_k, held_before_n, held_after_k,
          held_after_n, net, ci_low, ci_high, level, engines, model_changed, method)
        values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
          %s, %s, %s, %s, %s)
        on conflict (change_set_id, week) do update set snapshots = excluded.snapshots,
          tests = excluded.tests, evidence = excluded.evidence, verdict = excluded.verdict,
          reason = excluded.reason, changed_questions = excluded.changed_questions,
          changed_before_k = excluded.changed_before_k,
          changed_before_n = excluded.changed_before_n,
          changed_after_k = excluded.changed_after_k, changed_after_n = excluded.changed_after_n,
          held_questions = excluded.held_questions, held_before_k = excluded.held_before_k,
          held_before_n = excluded.held_before_n, held_after_k = excluded.held_after_k,
          held_after_n = excluded.held_after_n, net = excluded.net, ci_low = excluded.ci_low,
          ci_high = excluded.ci_high, level = excluded.level, engines = excluded.engines,
          model_changed = excluded.model_changed, method = excluded.method, computed_at = now()
        """,
        (brand_id, change_id, week, r.snapshots, r.tests, r.evidence, r.verdict, r.reason,
         r.changed.questions, r.changed.before_named, r.changed.before_total,
         r.changed.after_named, r.changed.after_total,
         h.questions if h else None, h.before_named if h else None,
         h.before_total if h else None, h.after_named if h else None,
         h.after_total if h else None, r.net, r.low, r.high, r.level, engines, model_changed,
         r.method),
    )  # fmt: skip


def _set_status(connection: Connection, brand_id: UUID, change_id: UUID, helped: bool) -> None:
    """BR-34: Verified only while the latest verdict is Helped; never before Done."""
    connection.execute(
        "update tasks t set status = case when %s then 'verified' else 'done' end "
        "where t.brand_id = %s and t.status = case when %s then 'done' else 'verified' end "
        "and t.id in (select j.task_id from edits e join opt_jobs j on j.id = e.job_id "
        "where e.change_set_id = %s)",
        (helped, brand_id, helped, change_id),
    )


def due(connection: Connection, now: datetime | None = None) -> list[tuple[UUID, date]]:
    """Brands with a change under test whose last ended week has no verdict yet."""
    found = []
    for (brand_id,) in connection.execute(
        "select distinct brand_id from change_sets where detected_live_at is not null "
        "and detected_live_at > now() - make_interval(weeks => %s)",
        (TEST_WEEKS + 2,),
    ).fetchall():
        week = current_week(connection, brand_id, now) - timedelta(weeks=1)
        missing = connection.execute(
            "select exists (select from change_sets c where c.brand_id = %s "
            "and c.detected_live_at is not null and not exists (select from verdicts v "
            "where v.change_set_id = c.id and v.week = %s))",
            (brand_id, week),
        ).fetchone()
        if missing and missing[0]:
            found.append((brand_id, week))
    return found
