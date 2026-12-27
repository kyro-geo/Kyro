"""Article output: Copy and Download as Markdown, HTML, text or Word, with the metadata block
and a placement hint (FR-5.4, BR-19, FT-19, D-086).

Kyro never publishes the article. Each export is recorded on the draft (the first one starts the
watch for the live page, FR-5.6); the owner publishes it themselves. The HTML is built from a
fixed safe subset of Markdown, and every other character is escaped: no text of the draft can
become markup, a script or an attribute.
"""

import html
import io
import re
import zipfile
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Path, Query, Response
from pydantic import BaseModel, Field

from kyro_api.auth import CurrentUser
from kyro_api.blog.drafts import Draft, load_draft
from kyro_api.brands import Input, OwnBrand, limits
from kyro_api.db import Database
from kyro_api.errors import problem, responses
from kyro_api.improve.export import _CONTENT_TYPES, _RELS, _paragraph
from kyro_api.improve.github import GitHubError, valid_path
from kyro_api.improve.github_routes import (
    GitHub,
    PullRequestOut,
    _connection,
    _failed,
    _require,
)

router = APIRouter(prefix="/api/brands/{brand_id}/blog", tags=["blog"])
Format = Literal["md", "html", "txt", "docx"]
_MEDIA = {
    "md": "text/markdown; charset=utf-8",
    "html": "text/html; charset=utf-8",
    "txt": "text/plain; charset=utf-8",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}
_LINK = re.compile(r"(!?)\[([^\]]*)\]\(([^)\s]+)\)")
_BOLD = re.compile(r"\*\*(.+?)\*\*")
_ITALIC = re.compile(r"(?<![*\w])\*(?!\s)(.+?)(?<!\s)\*(?![*\w])")
_CODE = re.compile(r"`([^`]+)`")
_SAFE_URL = re.compile(r"^(?:https?://|/)[^\s\"'<>`]*$")
_ORDERED = re.compile(r"^\d+[.)]\s+")


def _inline(text: str) -> str:
    """Escapes the line, then turns the safe inline marks back into tags. A link or image whose
    address is not http(s) or a site path stays as text."""
    out = []
    last = 0
    for match in _LINK.finditer(text):
        out.append(_marks(html.escape(text[last : match.start()], quote=True)))
        image, label, url = match.groups()
        if _SAFE_URL.match(url):
            safe = html.escape(url, quote=True)
            if image:
                out.append(f'<img src="{safe}" alt="{html.escape(label, quote=True)}">')
            else:
                out.append(f'<a href="{safe}">{_marks(html.escape(label, quote=True))}</a>')
        else:
            out.append(html.escape(match.group(0), quote=True))
        last = match.end()
    out.append(_marks(html.escape(text[last:], quote=True)))
    return "".join(out)


def _marks(escaped: str) -> str:
    escaped = _CODE.sub(r"<code>\1</code>", escaped)
    escaped = _BOLD.sub(r"<strong>\1</strong>", escaped)
    return _ITALIC.sub(r"<em>\1</em>", escaped)


def to_html(body: str) -> str:
    """Headings, paragraphs, lists, quotes and code blocks; everything else is text."""
    out: list[str] = []
    lines = body.replace("\r\n", "\n").split("\n")
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if line.startswith("```"):
            code = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i])
                i += 1
            out.append(f"<pre><code>{html.escape(chr(10).join(code))}</code></pre>")
        elif line.startswith("#"):
            level = min(len(line) - len(line.lstrip("#")), 6)
            out.append(f"<h{level}>{_inline(line.lstrip('#').strip())}</h{level}>")
        elif line.startswith(("- ", "* ", "+ ")) or _ORDERED.match(line):
            tag = "ol" if _ORDERED.match(line) else "ul"
            items = []
            while i < len(lines) and (
                lines[i].strip().startswith(("- ", "* ", "+ ")) or _ORDERED.match(lines[i].strip())
            ):
                item = _ORDERED.sub("", lines[i].strip()) if tag == "ol" else lines[i].strip()[2:]
                items.append(f"<li>{_inline(item.strip())}</li>")
                i += 1
            out.append(f"<{tag}>{''.join(items)}</{tag}>")
            continue
        elif line.startswith(">"):
            out.append(f"<blockquote><p>{_inline(line.lstrip('>').strip())}</p></blockquote>")
        elif line:
            out.append(f"<p>{_inline(line)}</p>")
        i += 1
    return "\n".join(out)


def metadata(draft: Draft) -> list[tuple[str, str]]:
    seo = draft.seo
    return [(label, str(seo.get(key) or "")) for key, label in (
        ("meta_title", "Meta title"), ("meta_description", "Meta description"),
        ("slug", "URL slug"), ("canonical_url", "Canonical URL"),
        ("focus_keyword", "Focus keyword"), ("og_title", "OG title"),
        ("og_description", "OG description"),
    )]  # fmt: skip


def hint(draft: Draft) -> str:
    """Where it goes: a new page of its own, never inside another page."""
    slug = str(draft.seo.get("slug") or "your-article")
    return (f"Publish it as a new page on your site, for example under /blog/{slug}. Link to it "
            "from the related pages that Checks lists.")  # fmt: skip


def as_markdown(draft: Draft) -> str:
    block = "\n".join(f"{label}: {value}" for label, value in metadata(draft) if value)
    return f"---\n{block}\n---\n\n# {draft.title}\n\n{draft.body}\n"


def as_html(draft: Draft) -> str:
    seo = draft.seo
    head = [f"<title>{html.escape(str(seo.get('meta_title') or draft.title))}</title>"]
    if seo.get("meta_description"):
        content = html.escape(str(seo["meta_description"]), quote=True)
        head.append(f'<meta name="description" content="{content}">')
    for key, prop in (("og_title", "og:title"), ("og_description", "og:description")):
        if seo.get(key):
            head.append(f'<meta property="{prop}" content="{html.escape(str(seo[key]), True)}">')
    canonical = str(seo.get("canonical_url") or "")
    if _SAFE_URL.match(canonical):
        head.append(f'<link rel="canonical" href="{html.escape(canonical, quote=True)}">')
    return (
        '<!DOCTYPE html>\n<html><head><meta charset="utf-8">' + "".join(head) + "</head><body>\n"
        f"<!-- Kyro article draft. {html.escape(hint(draft))} -->\n"
        f"<h1>{html.escape(draft.title)}</h1>\n{to_html(draft.body)}\n</body></html>\n"
    )


def as_text(draft: Draft) -> str:
    lines = [draft.title, ""]
    for raw in draft.body.split("\n"):
        line = raw.strip()
        if not line.startswith("```"):
            lines.append(line.lstrip("#").strip())
    lines += ["", *(f"{label}: {value}" for label, value in metadata(draft) if value)]
    return "\n".join(lines) + "\n"


def as_docx(draft: Draft) -> bytes:
    paragraphs = [_paragraph(draft.title, bold=True)]
    for raw in draft.body.split("\n"):
        line = raw.strip()
        if line.startswith("```"):
            continue
        heading = line.startswith("#")
        paragraphs.append(_paragraph(line.lstrip("#").strip(), bold=heading))
    paragraphs += [_paragraph(f"{label}: {value}") for label, value in metadata(draft) if value]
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


def record(
    connection: Database, brand_id: UUID, draft_id: UUID, kind: str, ref: str | None = None
) -> None:
    """The first export starts the watch for the live page; later ones keep its date. Call it
    in the transaction that reads the text: the row stays locked, so a discard waits and then
    refunds nothing, and a discarded draft is never exported (404)."""
    row = connection.execute(
        "update article_drafts set export_kind = coalesce(export_kind, %s), "
        "export_ref = coalesce(%s, export_ref), exported_at = coalesce(exported_at, now()) "
        "where brand_id = %s and id = %s and discarded_at is null returning id",
        (kind, ref, brand_id, draft_id),
    ).fetchone()
    if row is None:
        raise problem(404, "draft_not_found", "We can't find this draft.")


class Copy(BaseModel):
    markdown: str
    html: str
    metadata: dict[str, str]
    hint: str


DraftId = Annotated[UUID, Path()]


@router.post("/drafts/{draft_id}/copy", operation_id="copyArticle",
             responses=responses(401, 402, 403, 404))  # fmt: skip
def copy(draft_id: DraftId, brand: OwnBrand, user: CurrentUser, connection: Database) -> Copy:
    """The text to copy, with the metadata block. Kyro records the copy; publishing is theirs."""
    limits(connection, user).require("blog_writer")
    limits(connection, user).require("export")
    with connection.transaction():
        record(connection, brand.id, draft_id, "copy")
        draft = load_draft(connection, brand.id, draft_id)
    return Copy(markdown=as_markdown(draft), html=as_html(draft),
                metadata={label: value for label, value in metadata(draft) if value},
                hint=hint(draft))  # fmt: skip


@router.get("/drafts/{draft_id}/export", operation_id="exportArticle", response_class=Response,
            responses=responses(401, 402, 403, 404))  # fmt: skip
def export(
    draft_id: DraftId,
    brand: OwnBrand,
    user: CurrentUser,
    connection: Database,
    format: Annotated[Format, Query()] = "md",
) -> Response:
    limits(connection, user).require("blog_writer")
    limits(connection, user).require("export")
    with connection.transaction():
        record(connection, brand.id, draft_id, "download")
        draft = load_draft(connection, brand.id, draft_id)
    body = as_docx(draft) if format == "docx" else {
        "md": as_markdown, "html": as_html, "txt": as_text
    }[format](draft).encode()  # fmt: skip
    name = f"{str(draft.seo.get('slug') or 'kyro-article')[:60]}.{format}"
    return Response(body, media_type=_MEDIA[format], headers={
        "Content-Disposition": f'attachment; filename="{name}"',
        "X-Content-Type-Options": "nosniff",
    })  # fmt: skip


class ArticlePullRequest(Input):
    # Where the file goes in the repository; by default content/blog/<slug>.md.
    path: str | None = Field(default=None, min_length=1, max_length=300)


@router.post(
    "/drafts/{draft_id}/pull-request",
    operation_id="openArticlePullRequest",
    responses=responses(401, 402, 403, 404, 409, 422, 502, 503),
)
def open_article_pull_request(
    draft_id: DraftId,
    body: ArticlePullRequest,
    brand: OwnBrand,
    user: CurrentUser,
    connection: Database,
    github: GitHub,
) -> PullRequestOut:
    """FR-5.4 (Pro): a pull request that adds only the article file, on a new `kyro/` branch.
    The owner reviews and merges it on GitHub; Kyro never merges or publishes."""
    rights = limits(connection, user)
    rights.require("article_pull_request")  # First, so that Free is told the plan it needs.
    rights.require("blog_writer")
    app = _require(github)
    found = _connection(connection, brand.id)
    if found is None or found[1] is None:
        raise problem(409, "github_not_connected", "Connect GitHub and choose a repository.")
    # The draft stays locked while GitHub is called: a discard waits, then refunds nothing.
    with connection.transaction():
        locked = connection.execute(
            "select id from article_drafts where brand_id = %s and id = %s "
            "and discarded_at is null for update",
            (brand.id, draft_id),
        ).fetchone()
        if locked is None:
            raise problem(404, "draft_not_found", "We can't find this draft.")
        draft = load_draft(connection, brand.id, draft_id)
        slug = str(draft.seo.get("slug") or "kyro-article")[:80]
        path = body.path or f"content/blog/{slug}.md"
        if not valid_path(path) or not path.endswith((".md", ".mdx", ".markdown")):
            raise problem(422, "github_bad_target", "Use a Markdown file path in the repository.")
        title = f"Kyro: new article, {' '.join(draft.title.split())}"[:120]
        text = ("A new article drafted in Kyro. Review it, then merge it yourself if you "
                "agree. Kyro never merges or publishes.")  # fmt: skip
        try:
            pull = app.add_file(
                found[0], found[1], path, as_markdown(draft), change_id=draft_id.hex[:16],
                title=title, body=text,
            )  # fmt: skip
        except GitHubError as error:
            raise _failed(error) from None
        record(connection, brand.id, draft_id, "pull_request", pull.url)
    return PullRequestOut(url=pull.url, branch=pull.branch, base=pull.base)
