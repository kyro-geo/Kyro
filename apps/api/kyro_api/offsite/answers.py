"""The stored answers that Off-Site reads: the latest weeks of weekly probing, with their
citations and the businesses each answer names (FR-2.6, BR-29, D-090).

Spot-checks are left out, so a section counts the same panel of questions each week. A failed
run is not an answer (NFR-6).
"""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Any
from uuid import UUID

import psycopg

from kyro_api.offsite.sources import domain_of

Connection = psycopg.Connection[Any]


@dataclass(frozen=True)
class Citation:
    url: str
    title: str | None
    domain: str
    is_own: bool


@dataclass(frozen=True)
class Answer:
    run_id: UUID
    prompt_id: UUID
    question: str
    engine: str
    week: date
    answered_at: datetime
    names_brand: bool
    others: tuple[str, ...]  # Other businesses the answer names, best rank first.
    citations: tuple[Citation, ...]


@dataclass(frozen=True)
class Window:
    weeks: tuple[date, ...]  # Newest first; at most the number asked for.
    answers: tuple[Answer, ...]
    brand_domain: str
    competitor_domains: frozenset[str]

    @property
    def latest(self) -> tuple[Answer, ...]:
        return tuple(a for a in self.answers if self.weeks and a.week == self.weeks[0])

    @property
    def data_as_of(self) -> datetime | None:
        return max((a.answered_at for a in self.latest), default=None)

    def excluded(self, domain: str) -> bool:
        """The brand's own site and the tracked competitors' sites are not Off-Site sources."""
        return any(domain == d or domain.endswith(f".{d}") for d in
                   (self.brand_domain, *self.competitor_domains) if d)  # fmt: skip


_ANSWERS = """
with weeks as (
  select distinct week from probe_runs
  where brand_id = %(brand)s and status = 'succeeded' and spot_check_id is null
  order by week desc limit %(weeks)s
)
select r.id, r.prompt_id, p.text, r.engine, r.week, r.answered_at,
  exists (select from mentions m where m.run_id = r.id and m.is_own),
  array(select m.name from mentions m where m.run_id = r.id and not m.is_own
        order by m.rank nulls last, m.name),
  coalesce((select jsonb_agg(jsonb_build_array(c.url, c.title, c.domain, c.is_own)
                             order by c.position)
            from citations c where c.run_id = r.id), '[]')
from probe_runs r
join prompts p on p.id = r.prompt_id and p.status <> 'removed'
where r.brand_id = %(brand)s and r.status = 'succeeded' and r.spot_check_id is null
  and r.week in (select week from weeks)
order by r.week desc, r.answered_at, r.id
"""


def _answer(row: tuple[Any, ...]) -> Answer:
    return Answer(
        run_id=row[0], prompt_id=row[1], question=row[2], engine=row[3], week=row[4],
        answered_at=row[5], names_brand=row[6], others=tuple(row[7]),
        citations=tuple(Citation(u, t, domain_of(u) or d, own) for u, t, d, own in row[8]),
    )  # fmt: skip


def load(connection: Connection, brand_id: UUID, *, weeks: int = 2) -> Window:
    """Reads with the caller's rights: call it in the user's transaction (RLS)."""
    brand = connection.execute("select domain from brands where id = %s", (brand_id,)).fetchone()
    if brand is None:
        raise LookupError("brand not found")
    competitors = frozenset(
        domain_of(f"https://{row[0]}")
        for row in connection.execute(
            "select domain from competitors where brand_id = %s and domain is not null",
            (brand_id,),
        )
    )
    answers = tuple(
        _answer(row) for row in connection.execute(_ANSWERS, {"brand": brand_id, "weeks": weeks})
    )
    found = sorted({a.week for a in answers}, reverse=True)
    return Window(tuple(found), answers, domain_of(f"https://{brand[0]}"), competitors)
