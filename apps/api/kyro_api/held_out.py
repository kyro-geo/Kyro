"""Held-out assignment: when a change set is made, which questions measure it, and which similar
pages are left unchanged to compare it with (FR-8.8, Algorithm 10, BR-36, D-071).

The changed group is every tracked question the changed page answers best (`prompt_coverage`,
Algorithm 8). The held-out group is the questions of up to `MAX_PAGES` other pages of the brand,
most similar first (page embeddings), that answer at least one tracked question and were not
changed through Kyro in the last `QUIET_WEEKS` weeks. Pages are added until the held-out group
has at least as many questions as the changed group, so the two sides are not too unequal.

Both groups are frozen in `holdout_groups`: coverage is counted again after every diagnosis, and
a verdict must always compare the same questions. Without any suitable page the change is
measured before and after only, which is weaker evidence and never called Helped or Lower.
"""

from typing import Any
from uuid import UUID

import psycopg

from kyro_api.verdict import MIN_QUESTIONS

Connection = psycopg.Connection[Any]
MAX_PAGES = 3
QUIET_WEEKS = 12  # A page changed through Kyro this recently is not "left unchanged".


def assign(connection: Connection, brand_id: UUID, change_set_id: UUID) -> int:
    """Freezes the groups of a new change set once. Returns the number of held-out pages."""
    row = connection.execute(
        "select page_id, exists (select from holdout_groups where change_set_id = c.id) "
        "from change_sets c where brand_id = %s and id = %s for update",
        (brand_id, change_set_id),
    ).fetchone()
    if row is None:
        raise LookupError("change set not found")
    page_id, done = row
    if done:
        return int(
            connection.execute(
                "select count(*) from holdout_groups where change_set_id = %s "
                "and role = 'held_out'",
                (change_set_id,),
            ).fetchone()[0]  # type: ignore[index]
        )
    changed = _questions(connection, brand_id, page_id)
    connection.execute(
        "insert into holdout_groups (brand_id, change_set_id, page_id, role, prompt_ids) "
        "values (%s, %s, %s, 'changed', %s)",
        (brand_id, change_set_id, page_id, changed),
    )
    if page_id is None:
        return 0
    candidates = connection.execute(
        """
        select p.id, 1 - (p.embedding <=> me.embedding) as similarity,
               array_agg(c.prompt_id order by c.prompt_id) as prompts
        from pages p
        join pages me on me.id = %(page)s
        join prompt_coverage c on c.page_id = p.id and c.brand_id = p.brand_id
        where p.brand_id = %(brand)s and p.competitor_id is null and p.gone_at is null
          and p.id <> %(page)s
          and not exists (
            select from change_sets s where s.page_id = p.id and s.brand_id = p.brand_id
              and s.id <> %(change)s
              and coalesce(s.exported_at, s.created_at) > now() - make_interval(weeks => %(quiet)s))
        group by p.id, p.embedding, me.embedding
        order by similarity desc nulls last, count(*) desc, p.id
        """,
        {"page": page_id, "brand": brand_id, "change": change_set_id, "quiet": QUIET_WEEKS},
    ).fetchall()
    held = 0
    questions = 0
    for candidate, similarity, prompts in candidates:
        if held >= MAX_PAGES or questions >= max(len(changed), MIN_QUESTIONS):
            break
        connection.execute(
            "insert into holdout_groups (brand_id, change_set_id, page_id, role, prompt_ids, "
            "similarity) values (%s, %s, %s, 'held_out', %s, %s)",
            (brand_id, change_set_id, candidate, list(prompts),
             None if similarity is None else max(-1.0, min(1.0, float(similarity)))),
        )  # fmt: skip
        held += 1
        questions += len(prompts)
    return held


def _questions(connection: Connection, brand_id: UUID, page_id: UUID | None) -> list[UUID]:
    if page_id is None:
        return []
    return [
        prompt
        for (prompt,) in connection.execute(
            "select prompt_id from prompt_coverage where brand_id = %s and page_id = %s "
            "order by prompt_id limit 200",
            (brand_id, page_id),
        )
    ]
