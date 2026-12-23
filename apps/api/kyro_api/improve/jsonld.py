"""Ready-to-paste JSON-LD (FR-4.5, FT-38, D-063).

Blocks are built in code from typed templates, never written by a model: the values come from the
brand's profile, the stored page and owner-written FAQ pairs, and every FAQ answer goes through
the fact guard. A value Kyro does not have becomes a marked placeholder such as `[ADD AUTHOR]`,
and the block is labelled incomplete instead of carrying an invented value.

`check` is the schema.org type check used before a block is shown and by evaluation 6: the
context, each type, the properties each type may hold, the properties Kyro requires of it, and
the form of URLs, dates, prices and currencies. Generated blocks are text to copy, never run:
`script` escapes "</" so a value cannot end the script element it is pasted into.
"""

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, Field

from kyro_api.auth import CurrentUser
from kyro_api.brands import Input, OwnBrand, limits
from kyro_api.db import Database
from kyro_api.errors import problem, responses
from kyro_api.improve.factguard import (
    PLACEHOLDERS,
    Edit,
    Source,
    claims,
    protected,
    validate,
)

CONTEXT = "https://schema.org"
BlockType = Literal["Organization", "FAQPage", "Article", "Product"]
TYPES: tuple[BlockType, ...] = ("Organization", "FAQPage", "Article", "Product")
MAX_FAQS = 10
_PLACEHOLDER = re.compile(r"\[ADD [A-Z ]+\]")


def placeholder(what: str) -> str:
    return f"[ADD {what.upper()}]"


# The schema.org check ----------------------------------------------------------------------------

# Per type: the properties it may hold, with the kind of value each takes, and those Kyro
# requires before it calls the block complete. Kinds: text, url, date, number, currency, country,
# or another type's name (a nested object).
_SCHEMA: dict[str, tuple[dict[str, str], set[str]]] = {
    "Organization": (
        {"name": "text", "url": "url", "telephone": "text", "email": "text",
         "address": "PostalAddress", "description": "text", "sameAs": "url", "logo": "url"},
        {"name", "url"},
    ),
    "PostalAddress": (
        {"addressLocality": "text", "addressCountry": "country", "streetAddress": "text",
         "postalCode": "text", "addressRegion": "text"},
        {"addressLocality"},
    ),
    "FAQPage": ({"mainEntity": "Question", "url": "url"}, {"mainEntity"}),
    "Question": ({"name": "text", "acceptedAnswer": "Answer"}, {"name", "acceptedAnswer"}),
    "Answer": ({"text": "text"}, {"text"}),
    "Article": (
        {"headline": "text", "url": "url", "mainEntityOfPage": "url", "datePublished": "date",
         "dateModified": "date", "author": "Person", "publisher": "Organization",
         "description": "text", "inLanguage": "text"},
        {"headline", "datePublished", "author", "publisher"},
    ),
    "Person": ({"name": "text", "url": "url"}, {"name"}),
    "LocalBusiness": (  # Page Builder only, when the owner gave an address (FR-6.6, FT-87).
        {"name": "text", "url": "url", "telephone": "text", "address": "PostalAddress",
         "description": "text"},
        {"name", "address"},
    ),
    "Product": (
        {"name": "text", "url": "url", "description": "text", "offers": "Offer",
         "brand": "Organization"},
        {"name", "offers"},
    ),
    "Offer": (
        {"price": "number", "priceCurrency": "currency", "url": "url", "availability": "url"},
        {"price", "priceCurrency"},
    ),
}  # fmt: skip
_DATE = re.compile(
    r"^\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:\d{2})?)?$"
)
_CURRENCIES = {"PKR", "USD", "GBP", "EUR", "AED", "SAR", "INR", "CAD", "AUD"}


@dataclass
class Checked:
    problems: list[str] = field(default_factory=list)  # Any of these makes the block invalid.
    missing: list[str] = field(default_factory=list)  # Placeholders left for the owner.

    @property
    def valid(self) -> bool:
        return not self.problems


def check(text: str, types: Sequence[str] = TYPES) -> Checked:
    """Parse one block and check it against the schema.org types above. `types` are the
    top-level types the caller builds."""
    out = Checked()
    try:
        block = json.loads(text)
    except json.JSONDecodeError as error:
        out.problems.append(f"Not valid JSON: {error.msg}.")
        return out
    if not isinstance(block, dict):
        out.problems.append("A block must be one JSON object.")
        return out
    if block.get("@context") != CONTEXT:
        out.problems.append(f'"@context" must be "{CONTEXT}".')
    kind = block.get("@type")
    if kind not in types:
        out.problems.append(f'"@type" must be one of {", ".join(types)}.')
        return out
    _check_object(block, str(kind), str(kind), out)
    return out


def _check_object(value: Any, kind: str, path: str, out: Checked) -> None:
    if not isinstance(value, dict):
        out.problems.append(f"{path} must be an object.")
        return
    if value.get("@type") != kind:
        out.problems.append(f'{path} must have "@type": "{kind}".')
    allowed, required = _SCHEMA[kind]
    for name in value:
        if name in ("@context", "@type"):
            continue
        if name not in allowed:
            out.problems.append(f"{path}.{name} is not a property of {kind}.")
    for name in sorted(required):
        if value.get(name) in (None, "", []):
            out.problems.append(f"{path}.{name} is required.")
    for name, expected in allowed.items():
        if name not in value:
            continue
        items = value[name] if isinstance(value[name], list) else [value[name]]
        if isinstance(value[name], list) and not value[name]:
            continue
        for i, item in enumerate(items):
            where = f"{path}.{name}" + (f"[{i}]" if isinstance(value[name], list) else "")
            _check_value(item, expected, where, out)


def _check_value(item: Any, expected: str, where: str, out: Checked) -> None:
    if expected in _SCHEMA:
        _check_object(item, expected, where, out)
        return
    if not isinstance(item, str) or not item.strip():
        out.problems.append(f"{where} must be non-empty text.")
        return
    if _PLACEHOLDER.fullmatch(item.strip()):
        out.missing.append(where)
        return
    if _PLACEHOLDER.search(item):
        out.missing.append(where)
    if expected == "url":
        parts = urlsplit(item)
        if parts.scheme not in ("http", "https") or not parts.netloc:
            out.problems.append(f"{where} must be an http or https URL.")
    elif expected == "date" and not _DATE.match(item):
        out.problems.append(f"{where} must be an ISO 8601 date.")
    elif expected == "number" and not re.fullmatch(r"\d+(?:\.\d{1,2})?", item):
        out.problems.append(f"{where} must be a number such as 5000 or 49.99.")
    elif expected == "currency" and item not in _CURRENCIES:
        out.problems.append(f"{where} must be an ISO 4217 currency code.")
    elif expected == "country" and not re.fullmatch(r"[A-Z]{2}", item):
        out.problems.append(f"{where} must be a two-letter country code.")


# Building blocks ---------------------------------------------------------------------------------


@dataclass(frozen=True)
class Brand:
    name: str | None
    domain: str
    city: str | None
    country: str | None


@dataclass(frozen=True)
class Page:
    url: str
    title: str | None
    text: str
    published_at: datetime | None
    modified_at: datetime | None


@dataclass(frozen=True)
class Faq:
    question: str
    answer: str


@dataclass
class Built:
    type: BlockType
    block: dict[str, Any]
    checked: Checked
    notes: list[str] = field(default_factory=list)  # What the fact guard did to FAQ answers.

    @property
    def json(self) -> str:
        return json.dumps(self.block, ensure_ascii=False, indent=2)

    @property
    def script(self) -> str:
        """Ready to paste into the page's <head>. "</" is escaped so no value can close the
        script element."""
        body = self.json.replace("</", "<\\/")
        return f'<script type="application/ld+json">\n{body}\n</script>'

    @property
    def complete(self) -> bool:
        return self.checked.valid and not self.checked.missing


def _organization(brand: Brand, sources: Sequence[str]) -> dict[str, Any]:
    block: dict[str, Any] = {
        "@context": CONTEXT,
        "@type": "Organization",
        "name": brand.name or placeholder("business name"),
        "url": f"https://{brand.domain}",
    }
    found: dict[str, str] = {}
    for text in sources:
        for key, value in protected(text).items():
            kind = key.split(":", 1)[0]
            found.setdefault(kind, value)
    if "phone" in found:
        block["telephone"] = found["phone"]
    if "email" in found:
        block["email"] = found["email"]
    if brand.city:
        address: dict[str, Any] = {"@type": "PostalAddress", "addressLocality": brand.city}
        if brand.country:
            address["addressCountry"] = brand.country
        block["address"] = address
    return block


def _date(value: datetime | None, what: str) -> str:
    return value.date().isoformat() if value else placeholder(what)


def build(
    kind: BlockType,
    *,
    brand: Brand,
    page: Page,
    sources: Sequence[str],
    faqs: Sequence[Faq] = (),
) -> Built:
    """One block of `kind` for `page`. `sources` are the texts a value may come from: the page and
    the brand's live evidence."""
    notes: list[str] = []
    organization = _organization(brand, sources)
    if kind == "Organization":
        block = organization
    elif kind == "FAQPage":
        entities = []
        allowed = [Source(text) for text in sources]
        for faq in faqs[:MAX_FAQS]:
            result = validate(Edit("", faq.answer), allowed, names=[brand.name or ""])
            answer = result.text if result.verdict != "rejected" else placeholder("answer")
            if result.verdict != "accepted":
                notes.append(f"{faq.question}: {result.reason}")
            entities.append(
                {
                    "@type": "Question",
                    "name": faq.question,
                    "acceptedAnswer": {"@type": "Answer", "text": answer},
                }
            )
        if not entities:  # A marked place for the owner's first question, never an invented one.
            entities.append(
                {
                    "@type": "Question",
                    "name": placeholder("question"),
                    "acceptedAnswer": {"@type": "Answer", "text": placeholder("answer")},
                }
            )
        block = {"@context": CONTEXT, "@type": "FAQPage", "mainEntity": entities}
    elif kind == "Article":
        publisher = {k: v for k, v in organization.items() if k != "@context"}
        block = {
            "@context": CONTEXT,
            "@type": "Article",
            "headline": (page.title or "").strip()[:110] or placeholder("headline"),
            "url": page.url,
            "mainEntityOfPage": page.url,
            "datePublished": _date(page.published_at, "date published"),
            "author": {"@type": "Person", "name": placeholder("author")},
            "publisher": publisher,
        }
        if page.modified_at:
            block["dateModified"] = _date(page.modified_at, "date modified")
    else:
        prices = [c for c in claims(page.text) if c.kind == "currency" and c.currency]
        offer: dict[str, Any] = {"@type": "Offer", "url": page.url}
        if prices:
            value = prices[0].value
            offer["price"] = f"{value:.2f}".removesuffix(".00")
            offer["priceCurrency"] = (prices[0].currency or "").upper()
        else:
            offer["price"] = placeholder("price")
            offer["priceCurrency"] = placeholder("currency")
        brand_block = {k: v for k, v in organization.items() if k not in ("@context",)}
        block = {
            "@context": CONTEXT,
            "@type": "Product",
            "name": (page.title or "").strip() or placeholder("product name"),
            "url": page.url,
            "brand": brand_block,
            "offers": offer,
        }
    built = Built(kind, block, Checked(), notes)
    built.checked = check(built.json)
    if any(p in built.json for p in PLACEHOLDERS):
        built.checked.missing.append("fact")
    return built


# The API ---------------------------------------------------------------------------------------

router = APIRouter(prefix="/api/brands/{brand_id}", tags=["improve"])


class FaqIn(Input):
    question: str = Field(min_length=3, max_length=300)
    answer: str = Field(min_length=1, max_length=1_000)


class JsonLdRequest(Input):
    type: BlockType
    faqs: list[FaqIn] = Field(default_factory=list, max_length=MAX_FAQS)


class JsonLdOut(BaseModel):
    type: BlockType
    json_ld: str  # The block itself, to paste or download.
    script: str  # The same block inside its <script> element.
    valid: bool  # Passes the schema.org type check.
    complete: bool  # No placeholder left.
    missing: list[str]  # Where a placeholder stands.
    problems: list[str]
    notes: list[str]  # What the fact guard changed in FAQ answers.
    credits: int  # Always 0: built in code (D-063).
    data_as_of: datetime | None  # When the page was last crawled.


@router.post(
    "/pages/{page_id}/jsonld",
    operation_id="buildJsonLd",
    responses=responses(400, 401, 402, 403, 404),
)
def build_jsonld(
    page_id: UUID, body: JsonLdRequest, brand: OwnBrand, user: CurrentUser, connection: Database
) -> JsonLdOut:
    """FR-4.5: one ready-to-paste JSON-LD block for one of the brand's pages, from the profile,
    the stored page and the owner's FAQ pairs. No model is called and no credit is used."""
    limits(connection, user).require("improve_fixes")
    row = connection.execute(
        "select b.name, b.domain, b.city, b.country, p.url, p.title, coalesce(p.text, ''), "
        "p.published_at, p.modified_at, c.finished_at from pages p "
        "join brands b on b.id = p.brand_id left join crawls c on c.id = p.last_crawl_id "
        "where p.brand_id = %s and p.id = %s and p.competitor_id is null and p.gone_at is null",
        (brand.id, page_id),
    ).fetchone()
    if row is None:
        raise problem(404, "page_not_found", "We can't find this page on your site.")
    name, domain, city, country, url, title, text, published, modified, crawled = row
    evidence = [
        found[0]
        for found in connection.execute(
            "select text from evidence_items where brand_id = %s and deleted_at is null",
            (brand.id,),
        )
    ]
    built = build(
        body.type,
        brand=Brand(name, domain, city, country),
        page=Page(url, title, text, published, modified),
        sources=[text, *evidence],
        faqs=[Faq(f.question, f.answer) for f in body.faqs],
    )
    return JsonLdOut(
        type=built.type, json_ld=built.json, script=built.script, valid=built.checked.valid,
        complete=built.complete, missing=built.checked.missing, problems=built.checked.problems,
        notes=built.notes, credits=0, data_as_of=crawled,
    )  # fmt: skip
