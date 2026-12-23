"""The written pages: preview and download (FR-6.6, FR-6.8, BR-19, BR-41, FT-87, D-101).

Kyro never publishes (BR-19). The owner previews each written page with its metadata and
character counts, then downloads one ZIP:

- one `.html` and one `.txt` file per written page, named by its address;
- `urls.txt` with the full address of every page, and `sitemap-snippet.xml` to paste into the
  site's sitemap;
- `hub.html`, the hub page that links every page of the batch;
- `README.txt`, which says what to check before publishing: flagged pages, placeholders left
  for the owner, and pages not written yet.

JSON-LD is built in code, never by the model: FAQPage only when the page has its FAQ, and
LocalBusiness only when the row gave an address (FT-87). Every block passes the schema.org check
of `kyro_api.improve.jsonld` before it is included.

The ZIP is refused when two pages would take one address. It is built whole in memory, so a
failure gives no partial file. The first download records `exported_at`; later downloads keep
that date, which starts the watch for the live pages (FR-6.8).
"""

import io
import json
import re
import zipfile
from dataclasses import dataclass
from html import escape
from typing import Annotated, Any
from uuid import UUID

import psycopg
from fastapi import APIRouter, Path, Response
from psycopg.rows import dict_row
from pydantic import BaseModel

from kyro_api.auth import CurrentUser
from kyro_api.brands import OwnBrand, limits
from kyro_api.db import Database
from kyro_api.errors import problem, responses
from kyro_api.improve import jsonld
from kyro_api.page_builder import template as templates

Connection = psycopg.Connection[Any]
META_TITLE_MAX = 60  # What search results usually show; longer titles are cut, not refused.
DESCRIPTION_MAX = 155
TYPES = ("FAQPage", "LocalBusiness")
_LEFT = re.compile(r"\[(?:ADD|DESCRIBE)[A-Z ]*\]")
_PLACES = ("city", "area")


@dataclass
class Rendered:
    slug: str
    url: str
    title: str
    meta_title: str
    description: str
    opening: str
    facts_heading: str
    facts: list[str]
    sections: list[tuple[str, str]]
    faq: list[dict[str, str]]
    blocks: list[str]  # JSON-LD, checked.
    flagged: bool
    placeholders: list[str]  # Left for the owner, in the order they appear.


@dataclass
class Loaded:
    status: str
    hub_title: str
    hub_url: str
    pages: list[Rendered]
    not_written: int
    collisions: list[str]


def page_url(domain: str, hub_path: str, slug: str) -> str:
    base = hub_path.rstrip("/")
    return f"https://{domain}{base}/{slug}/"


def _blocks(page: Rendered, brand: str, values: dict[str, str], data: dict[str, Any],
            city: str) -> list[str]:  # fmt: skip
    blocks: list[dict[str, Any]] = []
    if page.faq:
        blocks.append({
            "@context": jsonld.CONTEXT, "@type": "FAQPage", "url": page.url,
            "mainEntity": [{"@type": "Question", "name": q["question"],
                            "acceptedAnswer": {"@type": "Answer", "text": q["answer"]}}
                           for q in page.faq],
        })  # fmt: skip
    address = str(data.get("address") or "").strip()
    if address:
        place = next((values[v] for v in _PLACES if values.get(v)), city)
        business: dict[str, Any] = {
            "@context": jsonld.CONTEXT, "@type": "LocalBusiness", "name": brand, "url": page.url,
            "address": {"@type": "PostalAddress", "streetAddress": address,
                        "addressLocality": place or jsonld.placeholder("city")},
        }  # fmt: skip
        phone = str(data.get("phone") or "").strip()
        if phone:
            business["telephone"] = phone
        blocks.append(business)
    out = []
    for block in blocks:
        text = json.dumps(block, ensure_ascii=False, indent=2)
        if jsonld.check(text, TYPES).valid:  # Never ship a block that fails the check.
            out.append(text)
    return out


def load(connection: Connection, brand_id: UUID, batch_id: UUID) -> Loaded:
    with connection.cursor(row_factory=dict_row) as cursor:
        batch = cursor.execute(
            "select b.status, p.body, p.hub_path, r.domain, coalesce(r.city, '') as city, "
            "coalesce(nullif(r.name, ''), r.domain) as brand from pb_batches b "
            "join pb_templates p on p.id = b.template_id join brands r on r.id = b.brand_id "
            "where b.brand_id = %s and b.id = %s",
            (brand_id, batch_id),
        ).fetchone()
        if batch is None:
            raise problem(404, "batch_not_found", "We can't find this batch.")
        rows = cursor.execute(
            "select g.slug, g.title, g.description, g.opening, g.faq, g.flagged, g.checks, "
            "g.generated_at is not null as written, r.data, r.facts from pb_pages g "
            "join pb_rows r on r.id = g.row_id where g.batch_id = %s order by r.position",
            (batch_id,),
        ).fetchall()
    body = templates.Body.model_validate(batch["body"])
    brand, domain, hub_path = batch["brand"], batch["domain"], batch["hub_path"]
    pages = []
    for row in rows:
        if not row["written"]:
            continue
        values = dict(row["data"]["values"]) | {templates.BRAND: brand}

        def fill(text: str, values: dict[str, str] = values) -> str:
            return templates.fill(text, values, html=False)

        page = Rendered(
            slug=row["slug"], url=page_url(domain, hub_path, row["slug"]), title=row["title"],
            meta_title=fill(body.meta_title), description=row["description"],
            opening=row["opening"], facts_heading=fill(body.facts_heading),
            facts=list(row["facts"]),
            sections=[(fill(s.heading), fill(s.text)) for s in body.sections],
            faq=list(row["faq"] or []) if body.faq else [], blocks=[],
            flagged=row["flagged"], placeholders=[],
        )  # fmt: skip
        page.blocks = _blocks(page, brand, values, row["data"], batch["city"])
        texts = [page.title, page.meta_title, page.description, page.opening,
                 page.facts_heading, *page.facts, *(t for pair in page.sections for t in pair),
                 *(q[k] for q in page.faq for k in ("question", "answer"))]  # fmt: skip
        page.placeholders = list(dict.fromkeys(m for t in texts for m in _LEFT.findall(t)))
        pages.append(page)
    slugs = [r["slug"] for r in rows]
    collisions = sorted({s for s in slugs if slugs.count(s) > 1} | {
        r["slug"] for r in rows if (r["checks"] or {}).get("slug_problem") == "collision"
    })  # fmt: skip
    return Loaded(
        status=batch["status"], hub_title=fill_hub(body, brand),
        hub_url=f"https://{domain}{hub_path}", pages=pages,
        not_written=sum(not r["written"] for r in rows), collisions=collisions,
    )  # fmt: skip


def fill_hub(body: templates.Body, brand: str) -> str:
    """The hub is one page for the whole batch: a per-page variable in its title stays empty."""
    blank = dict.fromkeys(templates.placeholders(body.hub_title), "")
    text = templates.fill(body.hub_title, blank | {templates.BRAND: brand}, html=False)
    return " ".join(text.split())


# Files -------------------------------------------------------------------------------------------


def as_html(page: Rendered, hub_title: str, hub_url: str) -> str:
    """A plain page to paste into the site's editor. Every text is escaped; JSON-LD escapes "</"
    so no value can close its script element."""
    e = escape
    parts = [
        "<!DOCTYPE html>", '<html lang="en">', "<head>", '<meta charset="utf-8">',
        f"<title>{e(page.meta_title)}</title>",
        f'<meta name="description" content="{e(page.description)}">',
        f'<link rel="canonical" href="{e(page.url)}">',
        # Social tags (FR-6.8) repeat the title and description the preview shows.
        '<meta property="og:type" content="website">',
        f'<meta property="og:title" content="{e(page.meta_title)}">',
        f'<meta property="og:description" content="{e(page.description)}">',
        f'<meta property="og:url" content="{e(page.url)}">',
        *(f'<script type="application/ld+json">\n{b.replace("</", "<\\/")}\n</script>'
          for b in page.blocks),
        "</head>", "<body>", f"<h1>{e(page.title)}</h1>", f"<p>{e(page.opening)}</p>",
        f"<h2>{e(page.facts_heading)}</h2>", "<ul>",
        *(f"<li>{e(fact)}</li>" for fact in page.facts), "</ul>",
    ]  # fmt: skip
    for heading, text in page.sections:
        parts += [f"<h2>{e(heading)}</h2>", f"<p>{e(text)}</p>"]
    if page.faq:
        parts.append("<h2>Questions</h2>")
        for q in page.faq:
            parts += [f"<h3>{e(q['question'])}</h3>", f"<p>{e(q['answer'])}</p>"]
    parts += [f'<p><a href="{e(hub_url)}">{e(hub_title)}</a></p>', "</body>", "</html>", ""]
    return "\n".join(parts)


def as_text(page: Rendered) -> str:
    lines = [
        f"Address: {page.url}", f"Meta title: {page.meta_title}",
        f"Meta description: {page.description}", "", page.title, "", page.opening, "",
        page.facts_heading, *(f"- {fact}" for fact in page.facts), "",
    ]  # fmt: skip
    for heading, text in page.sections:
        lines += [heading, text, ""]
    for q in page.faq:
        lines += [q["question"], q["answer"], ""]
    return "\n".join(lines)


def hub(loaded: Loaded) -> str:
    links = "\n".join(
        f'<li><a href="{escape(p.url)}">{escape(p.title)}</a></li>' for p in loaded.pages
    )
    title = escape(loaded.hub_title)
    return (
        f'<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        f"<title>{title}</title>\n</head>\n<body>\n"
        f"<h1>{title}</h1>\n<ul>\n{links}\n</ul>\n</body>\n</html>\n"
    )


def sitemap(loaded: Loaded) -> str:
    urls = "\n".join(f"  <url><loc>{escape(p.url)}</loc></url>" for p in loaded.pages)
    return f"<!-- Add these to your sitemap.xml, inside <urlset>. -->\n{urls}\n"


def readme(loaded: Loaded) -> str:
    lines = [
        "Kyro Page Builder pages",
        "",
        "Kyro does not publish these pages. Read each one, fix anything marked below, then add "
        "it to your site yourself.",
        "",
        "Files: one .html (to paste into your site's editor) and one .txt per page, urls.txt "
        "with every address, sitemap-snippet.xml for your sitemap, and hub.html, a page that "
        "links them all.",
        "",
    ]
    flagged = [p.slug for p in loaded.pages if p.flagged]
    if flagged:
        lines += ["Flagged by the quality checks (too similar to another page or too little "
                  "unique content). Add real facts or leave these out:",
                  *(f"- {s}" for s in flagged), ""]  # fmt: skip
    left = [(p.slug, p.placeholders) for p in loaded.pages if p.placeholders]
    if left:
        lines += ["Placeholders to replace with your own words before publishing:",
                  *(f"- {s}: {', '.join(marks)}" for s, marks in left), ""]  # fmt: skip
    if loaded.not_written:
        lines += [f"{loaded.not_written} page(s) of this batch are not written yet and are not "
                  "in this file.", ""]  # fmt: skip
    if not flagged and not left:
        lines += ["No page is flagged and no placeholder is left.", ""]
    return "\n".join(lines)


def zip_of(loaded: Loaded) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as package:
        for page in loaded.pages:
            package.writestr(f"pages/{page.slug}.html",
                             as_html(page, loaded.hub_title, loaded.hub_url))  # fmt: skip
            package.writestr(f"pages/{page.slug}.txt", as_text(page))
        package.writestr("urls.txt", "".join(f"{p.url}\n" for p in loaded.pages))
        package.writestr("sitemap-snippet.xml", sitemap(loaded))
        package.writestr("hub.html", hub(loaded))
        package.writestr("README.txt", readme(loaded))
    return buffer.getvalue()


# The API -----------------------------------------------------------------------------------------

router = APIRouter(prefix="/api/brands/{brand_id}/page-builder", tags=["page-builder"])
BatchId = Annotated[UUID, Path()]


class PreviewPage(BaseModel):
    slug: str
    url: str
    title: str
    meta_title: str
    meta_title_chars: int
    description: str
    description_chars: int
    opening: str
    facts: list[str]
    faq: list[dict[str, str]]
    schema_types: list[str]
    flagged: bool
    placeholders: list[str]


class Preview(BaseModel):
    pages: list[PreviewPage]
    not_written: int
    meta_title_max: int
    description_max: int
    can_export: bool
    blocked: str | None  # Why the download is refused, in plain words.


def _blocked(loaded: Loaded) -> str | None:
    if not loaded.pages:
        return "No page of this batch is written yet."
    if loaded.collisions:
        return ("Two pages would take one address: " + ", ".join(loaded.collisions)
                + ". Change the rows or the address pattern.")  # fmt: skip
    return None


@router.get("/batches/{batch_id}/preview", operation_id="previewPages",
            responses=responses(401, 402, 403, 404))  # fmt: skip
def preview(batch_id: BatchId, brand: OwnBrand, user: CurrentUser,
            connection: Database) -> Preview:  # fmt: skip
    limits(connection, user).require("page_builder")
    loaded = load(connection, brand.id, batch_id)
    pages = [
        PreviewPage(
            slug=p.slug, url=p.url, title=p.title, meta_title=p.meta_title,
            meta_title_chars=len(p.meta_title), description=p.description,
            description_chars=len(p.description), opening=p.opening, facts=p.facts, faq=p.faq,
            schema_types=[json.loads(b)["@type"] for b in p.blocks], flagged=p.flagged,
            placeholders=p.placeholders,
        )
        for p in loaded.pages
    ]  # fmt: skip
    blocked = _blocked(loaded)
    return Preview(pages=pages, not_written=loaded.not_written, meta_title_max=META_TITLE_MAX,
                   description_max=DESCRIPTION_MAX, can_export=blocked is None,
                   blocked=blocked)  # fmt: skip


@router.get("/batches/{batch_id}/export", operation_id="exportPages", response_class=Response,
            responses=responses(401, 402, 403, 404, 409))  # fmt: skip
def export(batch_id: BatchId, brand: OwnBrand, user: CurrentUser,
           connection: Database) -> Response:  # fmt: skip
    rights = limits(connection, user)
    rights.require("page_builder")
    rights.require("export")
    with connection.transaction():
        # The row lock keeps a generation from finishing between the read and the record.
        locked = connection.execute(
            "select id from pb_batches where brand_id = %s and id = %s for update",
            (brand.id, batch_id),
        ).fetchone()
        if locked is None:
            raise problem(404, "batch_not_found", "We can't find this batch.")
        loaded = load(connection, brand.id, batch_id)
        blocked = _blocked(loaded)
        if blocked:
            code = "slug_collision" if loaded.collisions else "nothing_written"
            raise problem(409, code, blocked)
        body = zip_of(loaded)  # Whole before anything is recorded: no partial file.
        connection.execute(
            "update pb_batches set exported_at = coalesce(exported_at, now()) where id = %s",
            (batch_id,),
        )
    return Response(body, media_type="application/zip", headers={
        "Content-Disposition": 'attachment; filename="kyro-pages.zip"',
        "X-Content-Type-Options": "nosniff",
    })  # fmt: skip
