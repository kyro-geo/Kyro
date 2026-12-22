"""The Checks, SEO and Schema tabs of the article editor, re-run free after every edit (FR-5.3,
FR-5.5, BR-25, FT-66, FT-85, D-086).

Nothing here calls a model or spends a credit. The fact guard flags numbers and quotations that
the evidence store does not hold, and never changes the owner's text. The JSON-LD is built from
the FAQs visible in the article only, with author and date left as placeholders: Kyro never
invents them.
"""

import re
from collections.abc import Sequence
from typing import Any, Literal
from uuid import UUID

import psycopg
from pydantic import BaseModel

from kyro_api.blog.review import blocks_of, check, plain
from kyro_api.improve import jsonld
from kyro_api.improve.factguard import PLACEHOLDERS
from kyro_api.improve.pack import Evidence
from kyro_api.text import fold

Connection = psycopg.Connection[Any]
TITLE_MAX = 60
DESCRIPTION_MAX = 160
ANSWER_FIRST_MAX_WORDS = 70  # The opening answers in a short paragraph, before any heading.
MIN_HEADINGS = 2
MAX_RELATED_PAGES = 5
_IMAGE = re.compile(r"!\[([^\]]*)\]\(([^)\s]*)\)")
_ANY_PLACEHOLDER = re.compile(r"\[ADD [A-Z ]+\]")
_STOP = {"for", "the", "in", "of", "and", "a", "an", "to", "ka", "ki", "ke", "mein"}


class PassageCheck(BaseModel):
    kind: str
    where: str
    text: str
    verdict: Literal["accepted", "placeholder", "flagged", "rejected"]
    reasons: list[str]


class Check(BaseModel):
    id: str
    label: str
    passed: bool


class Schema(BaseModel):
    type: Literal["Article", "FAQPage"]
    json_ld: str
    valid: bool
    problems: list[str]
    placeholders: int


class RelatedPage(BaseModel):
    url: str
    title: str


class Checks(BaseModel):
    state: Literal["not_run", "checked"]  # An empty editor: the checks have not run (FR-5.5).
    words: int
    passages: list[PassageCheck]
    placeholders: int
    unsupported: int  # Passages with a number or quotation the evidence does not hold.
    checks: list[Check]  # Answer first, headings, FAQs, images and the SEO checks.
    schema_blocks: list[Schema]
    related_pages: list[RelatedPage]  # Link to them, and from them to the article.


def _words(text: str) -> list[str]:
    return [w for w in fold(text).split() if w not in _STOP]


def _has(text: str, keyword: str) -> bool:
    wanted = _words(keyword)
    found = set(_words(text))
    return bool(wanted) and all(w in found or w.removesuffix("s") in found for w in wanted)


def faqs_of(body: str) -> list[jsonld.Faq]:
    """Question and answer pairs under a level-2 heading that names FAQs: each "###" question
    and the paragraph after it. Code blocks are skipped."""
    found: list[jsonld.Faq] = []
    inside, question, fenced = False, None, False
    for raw in body.replace("\r\n", "\n").split("\n"):
        line = raw.strip()
        if line.startswith("```"):
            fenced = not fenced
            continue
        if fenced or not line:
            continue
        level = len(line) - len(line.lstrip("#"))
        text = line.lstrip("#").strip()
        if level and level <= 2:
            inside, question = "faq" in fold(text), None
        elif level and inside:
            question = text
        elif not level and inside and question:
            found.append(jsonld.Faq(question, plain(text)))
            question = None
    return found


def _schema(
    brand: jsonld.Brand, title: str, url: str, body: str, sources: Sequence[str]
) -> list[Schema]:
    page = jsonld.Page(url=url, title=title, text=body, published_at=None, modified_at=None)
    kinds: list[jsonld.BlockType] = ["Article"]
    faqs = faqs_of(body)
    if faqs:
        kinds.append("FAQPage")
    out = []
    for kind in kinds:
        built = jsonld.build(kind, brand=brand, page=page, sources=sources, faqs=faqs)
        out.append(Schema(type=kind, json_ld=built.script, valid=built.checked.valid,
                          problems=built.checked.problems,
                          placeholders=len(_ANY_PLACEHOLDER.findall(built.json))))  # fmt: skip
    return out


def run_checks(
    connection: Connection,
    brand_id: UUID,
    *,
    title: str,
    body: str,
    seo: dict[str, Any],
    evidence: Sequence[Evidence],
    names: Sequence[str],
) -> Checks:
    words = len(body.split())
    if not body.strip():
        return Checks(state="not_run", words=0, passages=[], placeholders=0, unsupported=0,
                      checks=[], schema_blocks=[], related_pages=[])  # fmt: skip
    passages = check(body, evidence, names=names)
    blocks = blocks_of(body)
    first_heading = next((i for i, b in enumerate(blocks) if b[0] == "heading"), len(blocks))
    opening = next((b[2] for b in blocks[:first_heading] if b[0] == "paragraph"), "")
    images = _IMAGE.findall(body)
    meta_title = str(seo.get("meta_title") or "")
    description = str(seo.get("meta_description") or "")
    keyword = str(seo.get("focus_keyword") or "")
    slug = str(seo.get("slug") or "")
    first_paragraph = next((b[2] for b in blocks if b[0] == "paragraph"), "")
    found = [
        ("answer_first", "Answer-first opening",
         bool(opening) and len(opening.split()) <= ANSWER_FIRST_MAX_WORDS),
        ("headings", "Clear headings", sum(b[0] == "heading" for b in blocks) >= MIN_HEADINGS),
        ("faq", "FAQ section present", bool(faqs_of(body))),
        ("images_alt", "Every image has alt text", all(alt.strip() for alt, _ in images)),
        ("title_length", f"Title within {TITLE_MAX} characters",
         0 < len(meta_title) <= TITLE_MAX),
        ("description_length", f"Description within {DESCRIPTION_MAX} characters",
         0 < len(description) <= DESCRIPTION_MAX),
        ("keyword_title", "Focus keyword in title", _has(meta_title or title, keyword)),
        ("keyword_slug", "Focus keyword in slug", _has(slug.replace("-", " "), keyword)),
        ("keyword_description", "Focus keyword in meta description", _has(description, keyword)),
        ("keyword_first_paragraph", "Focus keyword in first paragraph",
         _has(first_paragraph, keyword)),
    ]  # fmt: skip
    row = connection.execute(
        "select name, domain, city, country from brands where id = %s", (brand_id,)
    ).fetchone()
    assert row is not None  # noqa: S101
    brand = jsonld.Brand(name=row[0], domain=row[1], city=row[2], country=row[3])
    url = str(seo.get("canonical_url") or f"https://{row[1]}/{slug or 'blog'}")
    return Checks(
        state="checked", words=words,
        passages=[PassageCheck(kind=p.kind, where=p.where, text=p.text, verdict=p.verdict,
                               reasons=p.reasons) for p in passages],
        placeholders=sum(body.count(p) for p in PLACEHOLDERS)
        + len([m for m in _ANY_PLACEHOLDER.findall(body) if m not in PLACEHOLDERS]),
        unsupported=sum(p.verdict == "flagged" and any("number" in r or "quotation" in r
                                                       for r in p.reasons) for p in passages),
        checks=[Check(id=i, label=label, passed=passed) for i, label, passed in found],
        schema_blocks=_schema(brand, title, url, body, [e.text for e in evidence]),
        related_pages=_related(connection, brand_id, f"{title} {keyword}"),
    )  # fmt: skip


def _related(connection: Connection, brand_id: UUID, topic: str) -> list[RelatedPage]:
    """The brand's pages that share the most words with the article: internal links out, and the
    pages that should link to it."""
    wanted = set(_words(topic)) - {""}
    rows = connection.execute(
        "select url, coalesce(title, '') from pages where brand_id = %s "
        "and competitor_id is null and gone_at is null order by url limit 500",
        (brand_id,),
    ).fetchall()
    scored = sorted(
        ((len(wanted & set(_words(f"{t} {u}"))), u, t) for u, t in rows), key=lambda r: -r[0]
    )
    return [RelatedPage(url=u, title=t) for score, u, t in scored[:MAX_RELATED_PAGES] if score]
