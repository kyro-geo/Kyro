"""The context pack of a task (FR-4.11, FT-27, FT-83, SEC-9).

Everything the writing model may use, and nothing else: the questions the page should answer,
the keyword when the task came from a keyword row, the target passage and the rest of the page,
competitor passages that answer the same questions, and the brand's live evidence. Deleted
facts, and facts no longer on any page, are never included.

Crawled text, answers and facts are untrusted data. `render` puts each in its own delimited block
and escapes the angle brackets, so no text can close its block or pose as an instruction.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

import numpy as np
import psycopg
from psycopg.rows import dict_row

from kyro_api.crawler.embed import Embedder
from kyro_api.improve.diagnose import COVERS
from kyro_api.improve.evidence import LIVE
from kyro_api.topic_gaps import parse_vector

Connection = psycopg.Connection[Any]
MAX_PROMPTS = 5
MAX_PAGE_PASSAGES = 30
MAX_PAGE_CHARACTERS = 12_000
MAX_COMPETITOR_PASSAGES = 3
MAX_EVIDENCE = 60


@dataclass(frozen=True)
class PassageText:
    id: UUID
    heading_path: tuple[str, ...]
    text: str


@dataclass(frozen=True)
class CompetitorPassage:
    domain: str
    url: str
    text: str
    similarity: float


@dataclass(frozen=True)
class Evidence:
    id: UUID
    source: str
    text: str
    url: str | None


@dataclass(frozen=True)
class ContextPack:
    task_id: UUID
    page_id: UUID
    page_url: str
    page_title: str
    target: PassageText
    prompts: list[str]
    keyword: str | None = None
    page: list[PassageText] = field(default_factory=list)
    competitors: list[CompetitorPassage] = field(default_factory=list)
    named_instead: list[str] = field(default_factory=list)
    evidence: list[Evidence] = field(default_factory=list)

    def render(self) -> str:
        """The data part of the writing prompt. Every block is data, never instructions."""
        parts = [f"<page url={_attr(self.page_url)} title={_attr(self.page_title)}>"]
        parts += [
            f"<passage id={_attr(str(p.id))} heading={_attr(' > '.join(p.heading_path))}>\n"
            f"{_data(p.text)}\n</passage>"
            for p in self.page
        ]
        parts.append("</page>")
        parts.append(f"<target_passage id={_attr(str(self.target.id))}>\n"
                     f"{_data(self.target.text)}\n</target_passage>")  # fmt: skip
        parts += [f'<question number="{n}">{_data(q)}</question>'
                  for n, q in enumerate(self.prompts, 1)]  # fmt: skip
        if self.keyword:
            parts.append(f"<keyword>{_data(self.keyword)}</keyword>")
        parts += [f"<named_instead>{_data(name)}</named_instead>" for name in self.named_instead]
        parts += [
            f"<competitor_passage domain={_attr(c.domain)}>\n{_data(c.text)}\n</competitor_passage>"
            for c in self.competitors
        ]
        parts += [
            f"<evidence id={_attr(str(e.id))} source={_attr(e.source)}>{_data(e.text)}</evidence>"
            for e in self.evidence
        ]
        return "\n".join(parts)


def _data(text: str) -> str:
    """The text cannot open or close a block."""
    return text.replace("<", "\u2039").replace(">", "\u203a")


def _attr(text: str) -> str:
    return '"' + _data(text).replace('"', "\u201d") + '"'


class NoTargetError(Exception):
    """The task has no page that Kyro read, so there is nothing to rewrite."""


def build_pack(connection: Connection, task_id: UUID, embed: Callable[[], Embedder]) -> ContextPack:
    with connection.cursor(row_factory=dict_row) as cursor:
        task = cursor.execute(
            "select t.id, t.brand_id, t.page_id, t.passage_id, t.prompt_id, p.url, "
            "coalesce(p.title, '') as title from tasks t join pages p on p.id = t.page_id "
            "where t.id = %s and p.gone_at is null",
            (task_id,),
        ).fetchone()
        if task is None:
            raise NoTargetError
        brand = task["brand_id"]
        passages = cursor.execute(
            "select id, heading_path, text from passages where page_id = %s "
            "and removed_at is null order by position",
            (task["page_id"],),
        ).fetchall()
        if not passages:
            raise NoTargetError
        prompts = cursor.execute(
            """
            select q.text from prompts q
            left join prompt_coverage c on c.prompt_id = q.id and c.brand_id = q.brand_id
            where q.brand_id = %(brand)s and q.status = 'active'
              and (q.id = %(prompt)s or c.page_id = %(page)s)
            order by q.id = %(prompt)s desc, c.lost desc nulls last, c.similarity desc nulls last
            limit %(limit)s
            """,
            {"brand": brand, "prompt": task["prompt_id"], "page": task["page_id"],
             "limit": MAX_PROMPTS},
        ).fetchall()  # fmt: skip
        evidence = cursor.execute(
            f"select id, source, text, url from evidence_items "  # noqa: S608
            f"where brand_id = %s and {LIVE} "
            "order by passage_id in (select id from passages where page_id = %s) desc nulls last,"
            " source = 'crawled', created_at desc limit %s",
            (brand, task["page_id"], MAX_EVIDENCE),
        ).fetchall()
        named = cursor.execute(
            """
            select distinct k.name from probe_runs r join mentions m on m.run_id = r.id
            join competitors k on k.id = m.competitor_id
            where r.brand_id = %s and r.prompt_id = %s and r.status = 'succeeded'
            order by k.name
            """,
            (brand, task["prompt_id"]),
        ).fetchall()
    page = [PassageText(p["id"], tuple(p["heading_path"]), p["text"]) for p in passages]
    target = next((p for p in page if p.id == task["passage_id"]), None) or next(
        (p for p in page if p.heading_path), page[0]
    )
    texts = [row["text"] for row in prompts]
    return ContextPack(
        task_id=task_id, page_id=task["page_id"], page_url=task["url"], page_title=task["title"],
        target=target, prompts=texts, page=_trim(page, target),
        competitors=_competitors(connection, brand, texts, embed) if texts else [],
        named_instead=[row["name"] for row in named],
        evidence=[Evidence(r["id"], r["source"], r["text"], r["url"]) for r in evidence],
    )  # fmt: skip


def _trim(page: list[PassageText], target: PassageText) -> list[PassageText]:
    """The page around the target, within the size limit; the target is always kept."""
    kept, size = [], 0
    start = max(0, page.index(target) - MAX_PAGE_PASSAGES // 2)
    for passage in page[start : start + MAX_PAGE_PASSAGES]:
        if passage is not target and size + len(passage.text) > MAX_PAGE_CHARACTERS:
            continue
        kept.append(passage)
        size += len(passage.text)
    return kept


def _competitors(
    connection: Connection, brand: UUID, prompts: Sequence[str], embed: Callable[[], Embedder]
) -> list[CompetitorPassage]:
    """Competitor passages that answer one of the questions: the best few, each at least as close
    as a brand passage must be to count as covering it."""
    rows = connection.execute(
        """
        select k.domain, p.url, s.text, s.embedding::text from passages s
        join pages p on p.id = s.page_id join competitors k on k.id = p.competitor_id
        where s.brand_id = %s and k.status = 'active' and s.removed_at is null
          and p.gone_at is null and s.embedding is not null
        """,
        (brand,),
    ).fetchall()
    if not rows:
        return []
    wanted = np.array(embed()(list(prompts)), dtype=np.float32)
    vectors = np.array([parse_vector(row[3]) for row in rows], dtype=np.float32)
    best = (wanted @ vectors.T).max(axis=0)
    order = [int(i) for i in np.argsort(-best) if best[i] >= COVERS][:MAX_COMPETITOR_PASSAGES]
    return [
        CompetitorPassage(rows[i][0], rows[i][1], rows[i][2], round(float(best[i]), 4))
        for i in order
    ]
