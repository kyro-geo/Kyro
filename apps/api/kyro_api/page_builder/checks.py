"""The free check of a batch: every valid row becomes a page, and each page gets its quality
checks and its address before any credit is used (FR-6.7, FR-6.8, Algorithm 13, D-102).

Runs in the worker, which has the embedding model. Safe to run twice: a batch that is no longer
waiting for its check is left alone, and its pages are written in one transaction.
"""

from typing import Any
from urllib.parse import urlsplit
from uuid import UUID

import psycopg
import structlog
from psycopg.types.json import Jsonb

from kyro_api.crawler.embed import Embedder
from kyro_api.page_builder import quality
from kyro_api.page_builder import template as templates
from kyro_api.settings import Settings

log = structlog.stdlib.get_logger(__name__)
Connection = psycopg.Connection[Any]


def thresholds(settings: Settings) -> quality.Thresholds:
    return quality.Thresholds(
        settings.page_builder_similarity_max,
        settings.page_builder_unique_share_min,
        settings.page_builder_facts_min,
    )


def _site_slugs(connection: Connection, brand_id: UUID) -> set[str]:
    """The last part of every address on the owner's site: a new page must not take one."""
    return {
        urlsplit(row[0]).path.rstrip("/").rsplit("/", 1)[-1].lower()
        for row in connection.execute(
            "select url from pages where brand_id = %s and competitor_id is null "
            "and gone_at is null",
            (brand_id,),
        )
    }


def run(connection: Connection, batch_id: UUID, *, embed: Embedder, settings: Settings) -> str:
    batch = connection.execute(
        "select b.brand_id, b.status, p.body, p.variables, p.slug_pattern, "
        "coalesce(nullif(r.name, ''), r.domain) from pb_batches b "
        "join pb_templates p on p.id = b.template_id join brands r on r.id = b.brand_id "
        "where b.id = %s",
        (batch_id,),
    ).fetchone()
    if batch is None:
        return "missing"
    brand_id, status, raw, variables, slug_pattern, brand = batch
    if status not in ("draft", "checking"):
        return str(status)
    body = templates.Body.model_validate(raw)
    rows = connection.execute(
        "select id, data, facts from pb_rows where batch_id = %s and validation = 'ok' "
        "order by position",
        (batch_id,),
    ).fetchall()
    pages = [quality.PageInput(dict(row[1]["values"]), list(row[2])) for row in rows]
    limits = thresholds(settings)
    texts = [quality.page_text(body, brand, page) for page in pages]
    compare = (
        [quality.variable_text(page) for page in pages]
        if settings.page_builder_similarity_on == "variable"
        else None
    )
    fixed = quality.fixed_words(body, brand, variables)
    results = quality.check(texts, [len(p.facts) for p in pages], fixed, embed, limits, compare)
    slugs = [templates.slug(slug_pattern, page.values) for page in pages]
    taken = _site_slugs(connection, brand_id)
    with connection.transaction():
        locked = connection.execute(
            "select status from pb_batches where id = %s for update", (batch_id,)
        ).fetchone()
        if locked is None or locked[0] not in ("draft", "checking"):
            return str(locked[0]) if locked else "missing"
        connection.execute("delete from pb_pages where batch_id = %s", (batch_id,))
        for i, (row, page, result) in enumerate(zip(rows, pages, results, strict=True)):
            slug = slugs[i]
            problem = "collision" if slugs.count(slug) > 1 else "exists" if slug in taken else None
            checks = result.stored() | {"slug_problem": problem}
            title = templates.fill(body.title, page.values | {templates.BRAND: brand}, html=False)
            connection.execute(
                "insert into pb_pages (brand_id, batch_id, row_id, slug, title, checks, flagged) "
                "values (%s, %s, %s, %s, %s, %s, %s)",
                (brand_id, batch_id, row[0], slug, title[:300], Jsonb(checks), result.flagged),
            )
        connection.execute(
            "update pb_batches set status = 'checked', checked_at = now(), thresholds = %s "
            "where id = %s",
            (Jsonb(limits.stored() | {"similarity_on": settings.page_builder_similarity_on}),
             batch_id),
        )  # fmt: skip
    log.info("page_batch_checked", batch_id=str(batch_id), pages=len(pages),
             flagged=sum(r.flagged for r in results))  # fmt: skip
    return "checked"
