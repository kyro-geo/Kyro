"""Share of Voice: snapshot and weekly trend (FR-3.2, Algorithm 16, D-009, D-054, D-055).

Share of Voice of a business in a week is k / n: of the n first weekly answers to non-branded
questions, the k that name it. The band is Wilson's 95% interval, with n counted as distinct
questions, as for the Measured Score (D-044): the same question asked on four engines is not four
independent questions. On a single engine each question has one first answer, so the band is the
plain Wilson band of k out of n. A change, a rank or a lead is called only when the bands do not
overlap (BR-36, Algorithm 16 step 5); otherwise it is "within noise".
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from math import floor
from typing import Any, Literal
from uuid import UUID

import psycopg
from psycopg.rows import dict_row

from kyro_api.measure.run import STALE, current_week
from kyro_api.measure.score import wilson
from kyro_api.measure.stats import Band, overlaps
from kyro_api.text import fold, position

SOV_VERSION = "2026-12-1"
WEEKS = 8  # The trend and the change cover the last 8 weekly snapshots (FR-3.2).
ALL = None  # The engine of the row that pools every engine.

Connection = psycopg.Connection[Any]
Change = Literal["up", "down", "within_noise"]


@dataclass(frozen=True)
class Answer:
    question: UUID
    engine: str
    names_own: bool  # As the Measured Score counts it: the owner's mention row.
    text: str  # The answer's text, folded once (kyro_api.text.fold).


@dataclass(frozen=True)
class Share:
    k: int
    n: int
    questions: int

    @property
    def band(self) -> Band:
        rate = self.k / self.n
        low, high = wilson(rate * self.questions, self.questions)
        return Band(rate, low, high)


def names(folded_text: str, names_of: Sequence[str]) -> bool:
    """D-054: the name, an alias or the domain as whole words, as for the owner's own name."""
    return any(position(folded_text, name) is not None for name in names_of if fold(name))


def count(
    answers: Sequence[Answer], competitors: Mapping[UUID, Sequence[str]]
) -> dict[UUID | None, Share]:
    """One week's counts for the owner (key None) and each competitor. Empty without answers."""
    if not answers:
        return {}
    n = len(answers)
    questions = len({answer.question for answer in answers})
    shares: dict[UUID | None, Share] = {
        None: Share(sum(a.names_own for a in answers), n, questions)
    }
    for competitor, names_of in competitors.items():
        shares[competitor] = Share(sum(names(a.text, names_of) for a in answers), n, questions)
    return shares


@dataclass(frozen=True)
class Trend:
    """Algorithm 16 for one business over its weekly snapshots, oldest first."""

    current: Share | None
    change_points: int | None  # Whole points, latest minus earliest of the window.
    change: Change | None  # None with fewer than two snapshots.


def trend(series: Sequence[Share | None]) -> Trend:
    present = [share for share in series if share is not None]
    if not present:
        return Trend(None, None, None)
    first, last = present[0], present[-1]
    if len(present) < 2:
        return Trend(last, None, None)
    before, after = first.band, last.band
    points = whole_points(after.value) - whole_points(before.value)
    if overlaps(before, after):
        change: Change = "within_noise"
    else:
        change = "up" if after.value > before.value else "down"
    return Trend(last, points, change)


def whole_points(share: float) -> int:
    """Half up, as the web app rounds, so the change equals the difference of the shown shares."""
    return floor(100 * share + 0.5)


@dataclass(frozen=True)
class Standing:
    rank: int  # 1 is the highest share.
    of: int
    within_noise: bool  # The band overlaps the band of a business next to it in the order.


def standings(current: Mapping[Any, Share]) -> dict[Any, Standing]:
    """Rank by share; on a tie the owner (key None) first, then by key, for a stable order. Tied
    businesses have the same band, so both read "within noise"."""
    order = sorted(
        current, key=lambda key: (-current[key].k / current[key].n, key is not None, str(key))
    )
    result = {}
    for place, key in enumerate(order):
        band = current[key].band
        neighbours = [order[i] for i in (place - 1, place + 1) if 0 <= i < len(order)]
        result[key] = Standing(
            place + 1, len(order), any(overlaps(band, current[n].band) for n in neighbours)
        )
    return result


# Storing ----------------------------------------------------------------------------------------

_ANSWERS = """
select r.prompt_id, r.engine, r.status, r.parsed_at is not null as parsed, r.answered_at,
  coalesce(r.answered_at, r.queued_at, r.created_at) < %s::timestamptz - %s::interval as lost,
  exists (select from mentions m where m.run_id = r.id and m.is_own) as names_own,
  coalesce(r.raw ->> 'names_text', s.raw ->> 'names_text', r.answer_text, s.answer_text) as text
from probe_runs r join prompts p on p.id = r.prompt_id
left join shared_answers s on s.id = r.shared_answer_id
where r.brand_id = %s and r.week = %s and r.run_no = 1 and r.spot_check_id is null
  and not p.is_branded
"""


def snapshot_week(
    connection: Connection, brand_id: UUID, week: date, *, now: datetime | None = None
) -> int:
    """Store one week's Share of Voice once the week is over, for each engine that has answers,
    and for all engines together. Returns the rows written. Safe to run again: the same answers
    give the same rows.

    Only a week that has ended in the user's time zone is stored: questions are asked on their own
    weekday (Algorithm 4), so a week in progress holds only some of them. A week with an answer
    still waiting or not read yet is not stored either. Failed answers are left out, as in the
    score; so is a run that stayed waiting past the stale limit, which nothing will finish once the
    week is over.

    "All engines" counts only the questions that every engine of the week answered (a balanced
    panel), and the row names its engines and how many questions it left out. So an engine that
    failed for some questions, or the whole week, never moves the pooled share (D-055)."""
    if week >= current_week(connection, brand_id, now):
        return 0
    with connection.transaction():
        connection.execute("select from brands where id = %s for no key update", (brand_id,))
        with connection.cursor(row_factory=dict_row) as cursor:
            rows = cursor.execute(
                _ANSWERS, (now or datetime.now(UTC), STALE, brand_id, week)
            ).fetchall()
            competitors = {
                row["id"]: [row["name"] or "", *row["aliases"], row["domain"]]
                for row in cursor.execute(
                    "select id, name, aliases, domain from competitors "
                    "where brand_id = %s and status = 'active'",
                    (brand_id,),
                )
            }
        by_engine: dict[str, list[dict[str, Any]]] = {}
        for row in rows:
            by_engine.setdefault(row["engine"], []).append(row)
        if not all(_finished(found) for found in by_engine.values()):
            return 0
        answered = {
            engine: [row for row in found if row["status"] == "succeeded" and row["parsed"]]
            for engine, found in by_engine.items()
        }
        groups: dict[str | None, list[dict[str, Any]]] = {
            engine: found for engine, found in answered.items() if found
        }
        left_out = {engine: 0 for engine in groups}
        if groups and len(groups) == len(by_engine):
            asked = {row["prompt_id"] for found in by_engine.values() for row in found}
            complete = set.intersection(
                *({row["prompt_id"] for row in found} for found in groups.values())
            )
            if complete:
                groups[ALL] = [
                    row
                    for found in groups.values()
                    for row in found
                    if row["prompt_id"] in complete
                ]
                left_out[ALL] = len(asked - complete)
        written = 0
        for engine, found in groups.items():
            answers = [
                Answer(row["prompt_id"], row["engine"], row["names_own"], fold(row["text"] or ""))
                for row in found
            ]
            engines = sorted({row["engine"] for row in found})
            as_of = max(row["answered_at"] for row in found)
            for competitor, share in count(answers, competitors).items():
                connection.execute(
                    """
                    insert into sov_snapshots (brand_id, competitor_id, engine, week, k, n,
                                               questions, engines, left_out, answered_through,
                                               config_version)
                    values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    on conflict (brand_id, competitor_id, engine, week) do update
                      set k = excluded.k, n = excluded.n, questions = excluded.questions,
                        engines = excluded.engines, left_out = excluded.left_out,
                        answered_through = excluded.answered_through,
                        config_version = excluded.config_version, computed_at = now()
                    """,
                    (brand_id, competitor, engine, week, share.k, share.n, share.questions,
                     engines, left_out[engine], as_of, SOV_VERSION),
                )  # fmt: skip
                written += 1
        return written


def _finished(rows: Sequence[Mapping[str, Any]]) -> bool:
    """Nothing is waiting: every answer is read, failed, or lost (still waiting or unread past the
    stale limit, so nothing will finish it now that the week is over)."""
    return all(
        row["lost"] or row["status"] == "failed" or (row["status"] == "succeeded" and row["parsed"])
        for row in rows
    )


def recent_weeks(connection: Connection, brand_id: UUID, now: datetime | None = None) -> list[date]:
    """The ended weeks with first answers, newest first: the weeks Share of Voice can show, for a
    recount after the competitors change."""
    this_week = current_week(connection, brand_id, now)
    rows = connection.execute(
        "select distinct week from probe_runs where brand_id = %s and run_no = 1 "
        "and spot_check_id is null and week < %s order by week desc limit %s",
        (brand_id, this_week, WEEKS),
    ).fetchall()
    return [week for (week,) in rows]


def unsnapshotted(connection: Connection, now: datetime | None = None) -> list[tuple[UUID, date]]:
    """Ended weeks of the last four with first answers but no Share of Voice yet: a brand whose
    measuring stopped (a plan change, a cap, an outage) gets no answer in the new week to count
    the last one. The daily catch-up counts them."""
    rows = connection.execute(
        """
        select distinct r.brand_id, r.week from probe_runs r
        where r.run_no = 1 and r.spot_check_id is null and r.status = 'succeeded'
          and r.week >= (%s::timestamptz)::date - 35
          and not exists (select from sov_snapshots s where s.brand_id = r.brand_id
                          and s.week = r.week and s.competitor_id is null)
        """,
        (now or datetime.now(UTC),),
    ).fetchall()
    return [(brand, week) for brand, week in rows]
