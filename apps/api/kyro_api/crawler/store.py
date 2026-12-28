"""Saves a crawl. Pages keep their row and passages keep their ID (D-024, FR-1.10)."""

from datetime import UTC, datetime
from typing import Any, LiteralString
from uuid import UUID

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from kyro_api.crawler.crawl import CrawledPage, Report
from kyro_api.crawler.embed import Embedder, Vector
from kyro_api.crawler.extract import Content, Passage
from kyro_api.crawler.progress import Tell, silent
from kyro_api.crawler.readiness import RUBRIC_VERSION, Site
from kyro_api.crawler.readiness import Report as Readiness

Connection = psycopg.Connection[Any]
TEXTS_AT_ONCE = 64
ROWS_AT_ONCE = 200

_PAGE: LiteralString = """
insert into pages (brand_id, competitor_id, last_crawl_id, url, title, description, language,
                   text, footer, headings, jsonld, questions, depth, content_hash, published_at,
                   modified_at, changed_at)
values (%(brand_id)s, %(competitor_id)s, %(crawl_id)s, %(url)s, %(title)s, %(description)s,
        %(language)s, %(text)s, %(footer)s, %(headings)s, %(jsonld)s, %(questions)s, %(depth)s,
        %(content_hash)s, %(published)s, %(modified)s, now())
on conflict (brand_id, competitor_id, url) do update set
  last_crawl_id = excluded.last_crawl_id, title = excluded.title,
  description = excluded.description, language = excluded.language, text = excluded.text,
  footer = excluded.footer, headings = excluded.headings, jsonld = excluded.jsonld,
  questions = excluded.questions, depth = excluded.depth, published_at = excluded.published_at,
  modified_at = excluded.modified_at, gone_at = null,
  changed_at = case when pages.content_hash is distinct from excluded.content_hash
                    then now() else pages.changed_at end,
  content_hash = excluded.content_hash
returning id
"""


def save_crawl(
    connection: Connection,
    brand_id: UUID,
    crawl_id: UUID,
    report: Report,
    embed: Embedder,
    competitor_id: UUID | None = None,
    tell: Tell = silent,
) -> None:
    """Store the report in one transaction. Doing it twice gives the same rows. A competitor's
    pages are kept apart from the brand's by `competitor_id` (FR-3.1)."""
    known = _known_vectors(connection, brand_id)
    missing = {
        passage.content_hash: passage
        for page in report.pages
        for passage in page.content.passages
        if passage.content_hash not in known
    }
    # Texts of one length together: the model fills each group up to its longest text.
    texts = sorted(missing.items(), key=lambda item: len(item[1].text))
    for start in range(0, len(texts), TEXTS_AT_ONCE):
        tell("understanding", start, len(texts), None)
        part = texts[start : start + TEXTS_AT_ONCE]
        vectors = embed([passage_text(passage) for _, passage in part])
        known |= {key: _short(vector) for (key, _), vector in zip(part, vectors, strict=True)}

    with connection.transaction():
        _save_pages(connection, brand_id, crawl_id, report.pages, known, competitor_id, tell)
        connection.execute(
            "update pages set gone_at = now() where brand_id = %s "
            "and competitor_id is not distinct from %s and gone_at is null and url = any(%s)",
            (brand_id, competitor_id, report.gone),
        )
        connection.execute(
            """
            update crawls set site_host = %s, skipped = %s, excluded_paths = %s,
              robots_reachable = %s, blocked_bots = %s, has_llms_txt = %s, stopped_early = %s
            where id = %s and brand_id = %s
            """,
            (
                report.site,
                Jsonb(report.skipped),
                report.excluded,
                report.robots_reachable,
                report.blocked_bots,
                report.has_llms_txt,
                report.stopped_early,
                crawl_id,
                brand_id,
            ),
        )


def _short(vector: Vector) -> str:
    """As Postgres reads it. More digits are lost there anyway (4-byte numbers)."""
    return f"[{','.join(f'{value:.7g}' for value in vector)}]"


def passage_text(passage: Passage) -> str:
    return ". ".join([*passage.heading_path[-2:], passage.text])


def _known_vectors(connection: Connection, brand_id: UUID) -> dict[str, str]:
    rows = connection.execute(
        "select content_hash, embedding::text from passages "
        "where brand_id = %s and embedding is not null",
        (brand_id,),
    )
    return dict(rows.fetchall())


def _save_pages(
    connection: Connection,
    brand_id: UUID,
    crawl_id: UUID,
    pages: list[CrawledPage],
    vectors: dict[str, str],
    competitor_id: UUID | None,
    tell: Tell,
) -> None:
    """Every statement of one kind is sent together, without waiting for each answer: with the
    database in another country, one trip for each passage took 12 minutes (D-145)."""
    with connection.pipeline():
        saved = [
            connection.execute(_PAGE, _page_values(brand_id, crawl_id, page, competitor_id))
            for page in pages
        ]
        # The statement always returns the row.
        ids: list[UUID] = [row[0] for cursor in saved if (row := cursor.fetchone())]
    stored = list(zip(ids, pages, strict=True))
    passages = [
        (
            brand_id,
            page_id,
            passage.stable_id,
            list(passage.heading_path),
            passage.text,
            passage.content_hash,
            vectors[passage.content_hash],
            position,
        )
        for page_id, page in stored
        for position, passage in enumerate(page.content.passages)
    ]
    with connection.cursor() as cursor:
        cursor.executemany(
            """
            insert into page_diagnostics (brand_id, page_id, crawl_id, http_status, word_count,
                                          flags)
            values (%s, %s, %s, %s, %s, %s)
            on conflict (page_id, crawl_id) do update set http_status = excluded.http_status,
              word_count = excluded.word_count, flags = excluded.flags
            """,
            [
                (brand_id, page_id, crawl_id, page.status, page.content.word_count,
                 Jsonb(_flags(page.content)))
                for page_id, page in stored
            ],
        )  # fmt: skip
        for start in range(0, len(passages), ROWS_AT_ONCE):
            tell("saving", start, len(passages), None)
            cursor.executemany(
                """
                insert into passages (brand_id, page_id, stable_id, heading_path, text,
                                      content_hash, embedding, position)
                values (%s, %s, %s, %s, %s, %s, %s, %s)
                on conflict (page_id, stable_id) do update set text = excluded.text,
                  content_hash = excluded.content_hash, embedding = excluded.embedding,
                  position = excluded.position, removed_at = null
                """,
                passages[start : start + ROWS_AT_ONCE],
            )
        cursor.executemany(
            "update passages set removed_at = now() "
            "where page_id = %s and removed_at is null and not stable_id = any(%s)",
            [
                (page_id, [passage.stable_id for passage in page.content.passages])
                for page_id, page in stored
            ],
        )


def _page_values(
    brand_id: UUID, crawl_id: UUID, page: CrawledPage, competitor_id: UUID | None
) -> dict[str, Any]:
    content = page.content
    return {
        "brand_id": brand_id,
        "competitor_id": competitor_id,
        "crawl_id": crawl_id,
        "url": content.url,
        "title": content.title,
        "description": content.description,
        "language": content.language,
        "text": content.text,
        "footer": content.footer,
        "headings": Jsonb(content.headings),
        "jsonld": Jsonb(content.jsonld),
        "questions": Jsonb(content.questions),
        "depth": page.depth,
        "content_hash": content.content_hash,
        "published": _time(content.published),
        "modified": _time(content.modified),
    }


def _flags(content: Content) -> dict[str, Any]:
    return {
        "thin": content.thin,
        "noindex": content.noindex,
        "needs_javascript": content.needs_javascript,
        "invalid_jsonld": content.invalid_jsonld,
        "has_list_or_table": content.has_list_or_table,
        "no_dates": content.published is None and content.modified is None,
        "links": content.links[:200],
    }


def _time(text: str | None) -> datetime | None:
    """Dates come from the page, so many are not dates."""
    try:
        time = datetime.fromisoformat(text or "")
        return (time if time.tzinfo else time.replace(tzinfo=UTC)).astimezone(UTC)
    except (ValueError, OverflowError):
        return None


def load_site(connection: Connection, brand_id: UUID, crawl_id: UUID) -> Site:
    """The pages of one crawl as the readiness rubric needs them, home page first."""
    with connection.cursor(row_factory=dict_row) as cursor:
        crawl = cursor.execute(
            "select robots_reachable, blocked_bots, has_llms_txt from crawls "
            "where id = %s and brand_id = %s",
            (crawl_id, brand_id),
        ).fetchone()
        pages = cursor.execute(
            """
            select p.*, d.flags from pages p
            join page_diagnostics d on d.page_id = p.id and d.crawl_id = %s
            where p.brand_id = %s order by p.depth, p.url
            """,
            (crawl_id, brand_id),
        ).fetchall()
        passages = cursor.execute(
            """
            select s.page_id, s.stable_id, s.heading_path, s.text, s.embedding::text as embedding
            from passages s join page_diagnostics d on d.page_id = s.page_id and d.crawl_id = %s
            where s.brand_id = %s and s.removed_at is null order by s.page_id, s.position
            """,
            (crawl_id, brand_id),
        ).fetchall()
    if crawl is None:
        raise LookupError("crawl not found")
    by_page: dict[UUID, list[dict[str, Any]]] = {}
    for passage in passages:
        by_page.setdefault(passage["page_id"], []).append(passage)
    contents: list[Content] = []
    vectors: list[Vector] = []
    for page in pages:
        own = by_page.get(page["id"], [])
        contents.append(_content(page, own))
        vectors += [_vector(passage["embedding"]) for passage in own]
    return Site(
        contents,
        vectors,
        robots_reachable=bool(crawl["robots_reachable"]),
        blocked_bots=crawl["blocked_bots"],
        has_llms_txt=bool(crawl["has_llms_txt"]),
    )


def _vector(text: str) -> Vector:
    return [float(value) for value in text.strip("[]").split(",")]


def _content(page: dict[str, Any], passages: list[dict[str, Any]]) -> Content:
    flags = page["flags"]
    return Content(
        url=page["url"],
        title=page["title"] or "",
        description=page["description"] or "",
        headings=[(level, text) for level, text in page["headings"]],
        passages=[Passage(p["stable_id"], tuple(p["heading_path"]), p["text"]) for p in passages],
        questions=[(question, answer) for question, answer in page["questions"]],
        jsonld=page["jsonld"],
        invalid_jsonld=flags["invalid_jsonld"],
        text=page["text"] or "",
        footer=page["footer"] or "",
        links=flags["links"],
        has_list_or_table=flags["has_list_or_table"],
        noindex=flags["noindex"],
        needs_javascript=flags["needs_javascript"],
    )


def save_readiness(
    connection: Connection, brand_id: UUID, crawl_id: UUID, report: Readiness
) -> None:
    connection.execute(
        """
        insert into readiness_reports (brand_id, crawl_id, score, band, checks, rubric_version)
        values (%s, %s, %s, %s, %s, %s)
        on conflict (crawl_id) do update set score = excluded.score, band = excluded.band,
          checks = excluded.checks, rubric_version = excluded.rubric_version, computed_at = now()
        """,
        (brand_id, crawl_id, report.score, report.band, Jsonb(report.checks_json()),
         RUBRIC_VERSION),
    )  # fmt: skip
