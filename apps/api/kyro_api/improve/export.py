"""Stage 8 of Improve Pages: a change set from the accepted edits, and its export (FR-4.6,
FR-4.13, API-11, D-064).

A change set holds the edits the owner accepted for one generation. Before it is made, every edit
is checked against the passage as it is stored now: if the page changed since the edit was
written (its SHA-256 differs), the edit is stale and the change set is refused, so Kyro never
hands over text written for an older page. The result is text to copy or a file to download:
plain text, HTML or Word. Kyro never publishes it (BR-15); the HTML is escaped text, not markup
taken from the model, and nothing in it runs.
"""

import hashlib
import html
import io
import zipfile
from dataclasses import dataclass
from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID
from xml.sax.saxutils import escape as xml_escape

import psycopg
from fastapi import APIRouter, Query
from fastapi.responses import Response
from pydantic import BaseModel

from kyro_api import held_out
from kyro_api.auth import CurrentUser
from kyro_api.brands import OwnBrand, limits
from kyro_api.db import Database
from kyro_api.errors import problem, responses
from kyro_api.text import printable

Connection = psycopg.Connection[Any]
Format = Literal["txt", "html", "docx"]
_MEDIA = {
    "txt": "text/plain; charset=utf-8",
    "html": "text/html; charset=utf-8",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


@dataclass(frozen=True)
class Applied:
    before: str
    after: str


def apply(passage: str, edits: list[tuple[str, str]]) -> Applied:
    """Each (original, final) replaces the original's first place in the passage; an edit with no
    original is a new block, added after it. Raises ValueError when an original is not there."""
    after = passage
    added = []
    for original, final in edits:
        if not original.strip():
            added.append(final)
            continue
        where = after.find(original)
        if where < 0:
            raise ValueError("an edit's original text is no longer in the passage")
        after = after[:where] + final + after[where + len(original) :]
    return Applied(passage, "\n\n".join([after, *added]) if added else after)


def digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


# Files -------------------------------------------------------------------------------------------


def as_text(title: str, url: str, blocks: list[Applied]) -> str:
    parts = [title, url, ""]
    for block in blocks:
        parts += [block.after, ""]
    return "\n".join(parts)


def fragment(blocks: list[Applied]) -> str:
    """The new text as escaped paragraphs, to paste into a page editor."""
    body = []
    for block in blocks:
        for paragraph in block.after.split("\n\n"):
            if paragraph.strip():
                lines = "<br>\n".join(html.escape(line) for line in paragraph.split("\n"))
                body.append(f"<p>{lines}</p>")
    return "\n".join(body)


def as_html(title: str, url: str, blocks: list[Applied]) -> str:
    return (
        '<!DOCTYPE html>\n<html><head><meta charset="utf-8">'
        f"<title>{html.escape(title)}</title></head><body>\n"
        f"<!-- Kyro change set for {html.escape(url)}. Review it, then paste it yourself. -->\n"
        + fragment(blocks)
        + "\n</body></html>\n"
    )


_CONTENT_TYPES = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.'
    'relationships+xml"/>'
    '<Default Extension="xml" ContentType="application/xml"/>'
    '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-'
    'officedocument.wordprocessingml.document.main+xml"/></Types>'
)
_RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
    'relationships/officeDocument" Target="word/document.xml"/></Relationships>'
)


def _paragraph(text: str, bold: bool = False) -> str:
    run = "<w:rPr><w:b/></w:rPr>" if bold else ""
    safe = xml_escape("".join(c for c in text if c in "\t" or printable(c)))
    return f'<w:p><w:r>{run}<w:t xml:space="preserve">{safe}</w:t></w:r></w:p>'


def as_docx(title: str, url: str, blocks: list[Applied]) -> bytes:
    """A minimal Word file: one paragraph per line, the title in bold."""
    paragraphs = [_paragraph(title, bold=True), _paragraph(url)]
    for block in blocks:
        paragraphs += [_paragraph(line) for line in block.after.split("\n")]
    document = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{''.join(paragraphs)}</w:body></w:document>"
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as package:
        package.writestr("[Content_Types].xml", _CONTENT_TYPES)
        package.writestr("_rels/.rels", _RELS)
        package.writestr("word/document.xml", document)
    return buffer.getvalue()


# Change sets -------------------------------------------------------------------------------------


def create(connection: Connection, brand_id: UUID, job_id: UUID) -> UUID:
    """The change set of a job's accepted edits, made once. 404 for an unknown job, 409 when no
    edit is accepted or the page changed since the edits were written."""
    with connection.transaction():
        job = connection.execute(
            "select page_id from opt_jobs where brand_id = %s and id = %s for update",
            (brand_id, job_id),
        ).fetchone()
        if job is None:
            raise problem(404, "job_not_found", "We can't find this job.")
        edits = connection.execute(
            "select e.id, e.change_set_id, e.source_hash, p.text from edits e "
            "left join passages p on p.id = e.passage_id "
            "where e.job_id = %s and e.decision = 'accepted' order by e.position, e.id",
            (job_id,),
        ).fetchall()
        if not edits:
            raise problem(409, "nothing_accepted", "Accept at least one edit first.")
        existing = next((row[1] for row in edits if row[1]), None)
        if existing:
            return UUID(str(existing))
        if any(text is None or digest(text) != source for _, _, source, text in edits):
            raise problem(
                409, "page_changed",
                "Your page changed after these edits were written. Run the rewrite again.",
            )  # fmt: skip
        row = connection.execute(
            "insert into change_sets (brand_id, page_id, prompt_panel) values (%s, %s, "
            "coalesce((select jsonb_agg(p.text order by p.text) from prompt_coverage c "
            "join prompts p on p.id = c.prompt_id where c.page_id = %s), '[]')) returning id",
            (brand_id, job[0], job[0]),
        ).fetchone()
        assert row is not None  # noqa: S101
        connection.execute(
            "update edits set change_set_id = %s where job_id = %s and decision = 'accepted'",
            (row[0], job_id),
        )
        # The questions that will judge this change, and the pages left unchanged (FR-8.8).
        held_out.assign(connection, brand_id, UUID(str(row[0])))
    return UUID(str(row[0]))


def blocks(
    connection: Connection, brand_id: UUID, change_set_id: UUID
) -> tuple[Any, list[Applied]]:
    found = connection.execute(
        "select c.id, c.export_kind, c.exported_at, c.created_at, coalesce(pg.title, ''), "
        "coalesce(pg.url, '') from change_sets c left join pages pg on pg.id = c.page_id "
        "where c.brand_id = %s and c.id = %s",
        (brand_id, change_set_id),
    ).fetchone()
    if found is None:
        raise problem(404, "change_set_not_found", "We can't find this change set.")
    by_passage: dict[UUID, tuple[str, list[tuple[str, str]]]] = {}
    for passage_id, text, original, final in connection.execute(
        "select e.passage_id, p.text, e.original, case when e.kind = 'faq' "
        "then e.question || E'\\n' || e.final_text else e.final_text end from edits e "
        "join passages p on p.id = e.passage_id where e.change_set_id = %s "
        "order by e.position, e.id",
        (change_set_id,),
    ):
        by_passage.setdefault(passage_id, (text, []))[1].append((original, final))
    try:
        applied = [apply(text, edits) for text, edits in by_passage.values()]
    except ValueError:
        raise problem(
            409, "page_changed", "Your page changed after these edits were written."
        ) from None
    return found, applied


# The API -----------------------------------------------------------------------------------------

router = APIRouter(prefix="/api/brands/{brand_id}", tags=["improve"])


class Block(BaseModel):
    before: str
    after: str


class ChangeSet(BaseModel):
    id: UUID
    export_kind: Literal["copy", "download", "pull_request"] | None
    exported_at: datetime | None
    created_at: datetime
    title: str
    url: str
    blocks: list[Block]
    html: str  # What "Copy HTML" copies: escaped paragraphs only.


def _out(connection: Connection, brand_id: UUID, change_set_id: UUID) -> ChangeSet:
    found, applied = blocks(connection, brand_id, change_set_id)
    return ChangeSet(
        id=found[0], export_kind=found[1], exported_at=found[2], created_at=found[3],
        title=found[4], url=found[5],
        blocks=[Block(before=b.before, after=b.after) for b in applied],
        html=fragment(applied),
    )  # fmt: skip


@router.post(
    "/opt-jobs/{job_id}/change-set",
    status_code=201,
    operation_id="createChangeSet",
    responses=responses(401, 402, 403, 404, 409),
)
def create_change_set(
    job_id: UUID, brand: OwnBrand, user: CurrentUser, connection: Database
) -> ChangeSet:
    """The accepted edits of a generation, applied to the passages as stored now."""
    limits(connection, user).require("export")
    return _out(connection, brand.id, create(connection, brand.id, job_id))


@router.get("/change-sets/{change_set_id}", operation_id="getChangeSet",
            responses=responses(401, 402, 403, 404, 409))  # fmt: skip
def get_change_set(
    change_set_id: UUID, brand: OwnBrand, user: CurrentUser, connection: Database
) -> ChangeSet:
    """A change set as made: its blocks and whether it was exported."""
    limits(connection, user).require("export")
    return _out(connection, brand.id, change_set_id)


def _exported(connection: Connection, change_set_id: UUID, kind: str) -> None:
    connection.execute(
        "update change_sets set export_kind = %s, exported_at = now() "
        "where id = %s and exported_at is null",
        (kind, change_set_id),
    )


@router.post(
    "/change-sets/{change_set_id}/copied",
    operation_id="markChangeSetCopied",
    responses=responses(401, 402, 403, 404, 409),
)
def mark_copied(
    change_set_id: UUID, brand: OwnBrand, user: CurrentUser, connection: Database
) -> ChangeSet:
    """The owner copied the text. Kyro only records it; publishing is theirs."""
    limits(connection, user).require("export")
    out = _out(connection, brand.id, change_set_id)
    _exported(connection, change_set_id, "copy")
    return out


@router.get(
    "/change-sets/{change_set_id}/export",
    operation_id="exportChangeSet",
    responses=responses(401, 402, 403, 404, 409),
    response_class=Response,
)
def export_change_set(
    change_set_id: UUID,
    brand: OwnBrand,
    user: CurrentUser,
    connection: Database,
    format: Annotated[Format, Query()] = "txt",
) -> Response:
    """The change set as a file: plain text, HTML or Word."""
    limits(connection, user).require("export")
    found, applied = blocks(connection, brand.id, change_set_id)
    title, url = found[4], found[5]
    body: bytes = (
        as_docx(title, url, applied)
        if format == "docx"
        else (as_html if format == "html" else as_text)(title, url, applied).encode()
    )
    _exported(connection, change_set_id, "download")
    name = f"kyro-change-{str(change_set_id)[:8]}.{format}"
    return Response(
        body,
        media_type=_MEDIA[format],
        headers={
            "Content-Disposition": f'attachment; filename="{name}"',
            "X-Content-Type-Options": "nosniff",
        },
    )
