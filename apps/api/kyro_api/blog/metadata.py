"""Suggest metadata for a draft: one credit, charged only when it is delivered (FR-5.3, BR-7,
BR-12, BR-25, D-086).

The writing model proposes the meta title and description, the focus keyword, the slug and the
social text from the draft. Each field passes the fact guard against the brand's live evidence,
as an article's SEO text does (`review.guard_seo`). The suggestion is delivered, and the credit
charged, only when the meta title and the meta description both pass; it is then saved as a new
version of the draft ("metadata"), so the owner can restore the old text. A retry with the same
idempotency key never charges twice.

The call is short, so the API makes it and answers when it is done. The spend guard logs it in
`llm_calls` with the exact model ID.
"""

import re
from decimal import Decimal
from importlib.resources import files
from typing import Annotated, Any
from uuid import UUID

import psycopg
from fastapi import APIRouter, Depends, Path
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from kyro_api import credits
from kyro_api.auth import CurrentUser
from kyro_api.blog import pack as packs
from kyro_api.blog.drafts import Draft, Seo, Text, _external, _version, load_draft
from kyro_api.blog.generation import _names
from kyro_api.blog.review import _PLACEHOLDER as _PLACEHOLDERS
from kyro_api.blog.review import guard_seo
from kyro_api.brands import Input, OwnBrand, limits
from kyro_api.db import Database
from kyro_api.errors import problem, responses
from kyro_api.improve.pack import MAX_EVIDENCE, Evidence, _attr, _data
from kyro_api.improve.writer import PRICES, Writer, schema
from kyro_api.measure.provider import MILLION, ProviderError, Usage, price_in
from kyro_api.measure.spend import Payer, SpendCapReachedError, SpendGuard
from kyro_api.settings import Settings, get_settings

router = APIRouter(prefix="/api/brands/{brand_id}/blog", tags=["blog"])
Connection = psycopg.Connection[Any]
ACTION = "suggest_metadata"
PROMPT_VERSION = "metadata.v1"
PROMPT = files(__package__).joinpath("prompts", f"{PROMPT_VERSION}.txt").read_text("utf-8")
MAX_OUTPUT_TOKENS = 8_000  # Thinking counts as output, as for rewrites.
# The start of the article is enough for its metadata, and keeps the call small.
MAX_ARTICLE_CHARS = 12_000
# The upper bound the spend guard holds: the article part, every fact (MAX_EVIDENCE of at most
# 500 characters), the title and the tags, at a conservative 1.5 characters a token (Urdu
# script takes more tokens than English).
MAX_INPUT_TOKENS = int((MAX_ARTICLE_CHARS + MAX_EVIDENCE * 520 + 3_000) / 1.5)
_FORMAT = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060-\u2064\ufeff]")


class Proposal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    meta_title: str = Field(max_length=200)
    meta_description: str = Field(max_length=400)
    slug: str = Field(max_length=200)
    focus_keyword: str = Field(max_length=100)
    og_title: str = Field(max_length=200)
    og_description: str = Field(max_length=400)


def render(brand: str, draft: Draft, evidence: list[Evidence]) -> str:
    parts = [
        f"<business name={_attr(brand)}></business>",
        f"<article language={_attr(draft.language)}>"
        f"<title>{_data(draft.title)}</title>{_data(draft.body[:MAX_ARTICLE_CHARS])}</article>",
    ]
    parts += [f"<evidence id={_attr(str(e.id))}>{_data(e.text)}</evidence>" for e in evidence]
    return "\n".join(parts)


def suggest(writer: Writer, content: str) -> tuple[Proposal, Usage]:
    found, usage = writer.structured(
        PROMPT, content, schema(Proposal), max_tokens=MAX_OUTPUT_TOKENS
    )
    try:
        return Proposal.model_validate(found), usage
    except ValidationError:
        raise ProviderError("rewrite_invalid", usage=usage) from None


def highest_cost(writer: Writer) -> Decimal:
    price = price_in(PRICES, writer.model)
    return (MAX_INPUT_TOKENS * price.input + MAX_OUTPUT_TOKENS * price.output) / MILLION


def get_writer(settings: Annotated[Settings, Depends(get_settings)]) -> Writer | None:
    key = settings.anthropic_api_key.get_secret_value()
    backup = settings.anthropic_api_key_2.get_secret_value()
    return Writer(key, settings.writer_model, backup_key=backup) if key else None


def get_spend_guard(
    connection: Database, settings: Annotated[Settings, Depends(get_settings)]
) -> SpendGuard:
    return SpendGuard(connection, settings.spend_cap_total_usd, settings.spend_cap_user_usd)


class SuggestMetadata(Input):
    idempotency_key: str = Field(min_length=8, max_length=100, pattern=r"^[A-Za-z0-9_-]+$")


class Suggested(BaseModel):
    draft: Draft
    charged: bool  # False when this key was already charged: nothing more was taken.
    # Fields the fact guard kept back, with the old text kept in their place. None on a retry
    # of a charged key: the first answer had them.
    left_out: list[str] | None


@router.post(
    "/drafts/{draft_id}/metadata",
    operation_id="suggestArticleMetadata",
    responses=responses(400, 401, 402, 403, 404, 409, 422, 429, 503),
)
def suggest_metadata(
    draft_id: Annotated[UUID, Path()],
    body: SuggestMetadata,
    brand: OwnBrand,
    user: CurrentUser,
    connection: Database,
    writer: Annotated[Writer | None, Depends(get_writer)],
    guard: Annotated[SpendGuard, Depends(get_spend_guard)],
) -> Suggested:
    """1 credit from the credit costs, charged only when the suggestion passes the fact guard."""
    rights = limits(connection, user)
    rights.require("blog_writer")
    if writer is None:
        raise problem(503, "writer_unavailable", "Writing is not switched on yet.")
    draft = load_draft(connection, brand.id, draft_id)
    if not draft.body.strip():
        raise problem(409, "draft_empty", "Write the article first.")
    evidence = packs.live_evidence(
        connection, brand.id, external=_external(connection, draft.job_id)
    )
    names = _names(connection, brand.id, [draft.city or ""], [draft.topic])
    found: dict[str, Any] = {}

    def generate() -> tuple[dict[str, str], list[str]]:
        proposal, _ = guard.paid(
            lambda: suggest(writer, render(brand.name or "", draft, evidence)),
            usage_of=lambda reply: reply[1],
            payer=Payer(user, brand.id),
            purpose=ACTION,
            provider=writer.provider,
            model=writer.model,
            highest_cost=highest_cost(writer),
        )
        seo, passages = guard_seo(proposal, evidence, names=names, title=draft.title)
        return seo, [p.where for p in passages if not p.kept]

    def save(transaction: psycopg.Connection[Any], result: tuple[dict[str, str], list[str]]) -> int:
        seo, left_out = result
        # Not delivered, so the credit is released: the title or description was kept back, or
        # is nothing but a placeholder.
        if any(k in left_out or len(_PLACEHOLDERS.sub("", seo[k]).strip()) < 3
               for k in ("meta_title", "meta_description")):  # fmt: skip
            return 0
        # The text as it is now, not as it was read: an autosave meanwhile is kept.
        row = transaction.execute(
            "select title, body, seo from article_drafts where id = %s and discarded_at is null "
            "for update",
            (draft_id,),
        ).fetchone()
        if row is None:
            found["gone"] = True
            return 0
        # Format characters (zero-width joiners, direction marks) are not storable text.
        kept = {k: _FORMAT.sub("", v) for k, v in seo.items() if k not in left_out and v}
        merged = {**row[2], **kept}
        fields = {k: str(merged.get(k) or "") for k in Seo.model_fields}
        text = Text.model_construct(title=row[0], body=row[1],
                                    seo=Seo.model_construct(None, **fields))  # fmt: skip
        _version(transaction, brand.id, draft_id, "metadata", text)
        found["left_out"] = left_out
        return 1

    try:
        credits.run_metered(
            connection, rights, brand_id=brand.id, action=ACTION, quantity=1,
            key=f"metadata:{draft_id}:{body.idempotency_key}", generate=generate, save=save,
        )  # fmt: skip
    except credits.ReservationSettledError as settled:
        if settled.reservation.state != "charged":
            raise problem(409, "not_delivered", "This suggestion was not delivered.") from None
        return Suggested(draft=load_draft(connection, brand.id, draft_id), charged=False,
                         left_out=None)  # fmt: skip
    except credits.GenerationInProgressError:
        raise problem(409, "generation_in_progress", "Kyro is already writing this.") from None
    except credits.NothingDeliveredError:
        if found.get("gone"):
            raise problem(404, "draft_not_found", "We can't find this draft.") from None
        raise problem(
            422, "metadata_not_delivered",
            "Kyro could not suggest a title and description your evidence supports. Nothing "
            "was charged. Add facts to your evidence list, or write them yourself.",
        ) from None  # fmt: skip
    except SpendCapReachedError:
        raise problem(429, "spend_cap_reached", "Writing is paused for today.") from None
    except ProviderError as failure:
        raise problem(
            503, failure.code, "The writing service failed. Nothing was charged."
        ) from None
    return Suggested(draft=load_draft(connection, brand.id, draft_id), charged=True,
                     left_out=found["left_out"])  # fmt: skip
