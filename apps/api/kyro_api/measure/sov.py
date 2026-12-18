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
from datetime import date
from typing import Any, Literal
from uuid import UUID

import psycopg
from psycopg.rows import dict_row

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
    points = round(100 * after.value) - round(100 * before.value)
    if overlaps(before, after):
        change: Change = "within_noise"
    else:
        change = "up" if after.value > before.value else "down"
    return Trend(last, points, change)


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
select r.prompt_id, r.engine, r.status, r.parsed_at is not null as parsed,
  exists (select from mentions m where m.run_id = r.id and m.is_own) as names_own,
  coalesce(r.raw ->> 'names_text', s.raw ->> 'names_text', r.answer_text, s.answer_text) as text
from probe_runs r join prompts p on p.id = r.prompt_id
left join shared_answers s on s.id = r.shared_answer_id
where r.brand_id = %s and r.week = %s and r.run_no = 1 and r.spot_check_id is null
  and not p.is_branded
"""


def snapshot_week(connection: Connection, brand_id: UUID, week: date) -> int:
    """Store one week's Share of Voice for each engine that has finished the week, and for all
    engines together once every engine has. Returns the rows written. Safe to run again: the same
    answers give the same rows. Failed answers are left out, as in the score; a week with an
    answer still waiting or not read yet is not stored, so it never shows a partial count."""
    with connection.transaction():
        connection.execute("select from brands where id = %s for no key update", (brand_id,))
        with connection.cursor(row_factory=dict_row) as cursor:
            rows = cursor.execute(_ANSWERS, (brand_id, week)).fetchall()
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
        finished = {
            engine: [
                Answer(row["prompt_id"], engine, row["names_own"], fold(row["text"] or ""))
                for row in found
                if row["status"] == "succeeded"
            ]
            for engine, found in by_engine.items()
            if _finished(found)
        }
        groups: dict[str | None, list[Answer]] = {
            engine: answers for engine, answers in finished.items() if answers
        }
        if by_engine and len(finished) == len(by_engine):
            groups[ALL] = [answer for answers in finished.values() for answer in answers]
        written = 0
        for engine, answers in groups.items():
            for competitor, share in count(answers, competitors).items():
                connection.execute(
                    """
                    insert into sov_snapshots (brand_id, competitor_id, engine, week, k, n,
                                               questions, config_version)
                    values (%s, %s, %s, %s, %s, %s, %s, %s)
                    on conflict (brand_id, competitor_id, engine, week) do update
                      set k = excluded.k, n = excluded.n, questions = excluded.questions,
                        config_version = excluded.config_version, computed_at = now()
                    """,
                    (brand_id, competitor, engine, week, share.k, share.n, share.questions,
                     SOV_VERSION),
                )  # fmt: skip
                written += 1
        return written


def _finished(rows: Sequence[Mapping[str, Any]]) -> bool:
    return not any(row["status"] in ("queued", "running") for row in rows) and all(
        row["parsed"] for row in rows if row["status"] == "succeeded"
    )


def recent_weeks(connection: Connection, brand_id: UUID) -> list[date]:
    """The weeks with first answers, newest first, for a recount after the competitors change."""
    rows = connection.execute(
        "select distinct week from probe_runs where brand_id = %s and run_no = 1 "
        "and spot_check_id is null order by week desc limit %s",
        (brand_id, WEEKS),
    ).fetchall()
    return [week for (week,) in rows]
