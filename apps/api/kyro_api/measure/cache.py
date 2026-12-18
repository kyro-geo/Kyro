"""The shared answer cache (D-008, D-046): one paid answer serves every brand that asks the same
generic question on the same engine, in the same market, language, UTC week and run.

It is used only when all of these hold: the `shared_cache` feature flag is on; the engine's terms
allow it (`engines.may_cache`); the question does not contain the brand's name; and the run is not
a spot-check (a spot-check always asks again). `shared_answers` holds no customer data: the generic
question, the answer, its sources, and the exact model that wrote it.
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from kyro_api.measure.engines import Answer, Citation

Connection = psycopg.Connection[Any]
FLAG = "shared_cache"


@dataclass(frozen=True)
class Key:
    normalized_text: str
    engine: str
    country: str
    city: str
    language: str
    week: date  # Monday of the ISO week in UTC.
    run_no: int


@dataclass(frozen=True)
class Shared:
    id: UUID
    model_id: str
    text: str
    names_text: str
    citations: list[Citation]
    search_suggestions: str | None


def _place(value: str | None) -> str:
    return " ".join((value or "").split()).casefold()


def key_for(connection: Connection, run_id: UUID, now: datetime | None = None) -> Key | None:
    """The cache key of a run, or None when this run must not use the cache."""
    with connection.cursor(row_factory=dict_row) as cursor:
        row = cursor.execute(
            """
            select p.normalized_text, p.language, p.is_branded, r.engine, r.run_no,
                   r.spot_check_id, e.may_cache, b.country, b.city,
                   coalesce((select f.enabled from feature_flags f where f.key = %s), false)
                     as flag
            from probe_runs r
            join prompts p on p.id = r.prompt_id
            join brands b on b.id = r.brand_id
            join engines e on e.id = r.engine
            where r.id = %s
            """,
            (FLAG, run_id),
        ).fetchone()
    if (
        row is None
        or not row["flag"]
        or not row["may_cache"]
        or row["is_branded"]
        or row["spot_check_id"] is not None
    ):
        return None
    day = (now or datetime.now(UTC)).astimezone(UTC).date()
    return Key(
        normalized_text=row["normalized_text"],
        engine=row["engine"],
        country=_place(row["country"]),
        city=_place(row["city"]),
        language=row["language"],
        week=date.fromordinal(day.toordinal() - day.weekday()),
        run_no=row["run_no"],
    )


def find(connection: Connection, key: Key) -> Shared | None:
    """The newest stored answer for this key, whichever model wrote it. The run then records that
    exact model, so the answer is never shown as another model's."""
    with connection.cursor(row_factory=dict_row) as cursor:
        row = cursor.execute(
            """
            select id, model_id, answer_text, raw from shared_answers
            where normalized_text = %s and engine = %s and country = %s and city = %s
              and language = %s and week = %s and run_no = %s
            order by answered_at desc limit 1
            """,
            (
                key.normalized_text, key.engine, key.country, key.city, key.language, key.week,
                key.run_no,
            ),
        ).fetchone()  # fmt: skip
    if row is None:
        return None
    raw = row["raw"]
    return Shared(
        id=row["id"],
        model_id=row["model_id"],
        text=row["answer_text"],
        names_text=raw["names_text"],
        citations=[Citation(c["url"], c["title"], c["domain"]) for c in raw["citations"]],
        search_suggestions=raw.get("search_suggestions"),
    )


def store(connection: Connection, key: Key, answer: Answer) -> UUID | None:
    """Keep a paid answer for the next brand. None when another worker stored one first for the
    same key and model; this run then keeps its own copy."""
    row = connection.execute(
        """
        insert into shared_answers (normalized_text, engine, model_id, country, city, language,
                                    week, run_no, answer_text, raw, answered_at)
        values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, now())
        on conflict (normalized_text, engine, model_id, country, city, language, week, run_no)
          do nothing
        returning id
        """,
        (
            key.normalized_text, key.engine, answer.usage.model_id, key.country, key.city,
            key.language, key.week, key.run_no, answer.text,
            Jsonb(
                {
                    "names_text": answer.names_text,
                    "response": answer.raw,
                    "search_suggestions": answer.search_suggestions,
                    "citations": [
                        {"url": c.url, "title": c.title, "domain": c.domain}
                        for c in answer.citations
                    ],
                }
            ),
        ),
    ).fetchone()  # fmt: skip
    return row[0] if row else None
