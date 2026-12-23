"""The per-page text the writing model proposes, and the one call that asks for it (FR-6.3,
FR-6.4, BR-7, BR-25, BR-41, D-101).

Up to `CHUNK` pages per call. Each page's data block holds only that row's values and facts, and
the block is data, never instructions. The model only proposes: every passage goes through the
fact guard against that page's own facts before anyone sees it.
"""

import json
from dataclasses import dataclass
from decimal import Decimal
from importlib.resources import files

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from kyro_api.improve.writer import PRICES, Writer, schema
from kyro_api.measure.provider import MILLION, ProviderError, Usage, price_in

PAGES_VERSION = "pages.v1"
PAGES = files(__package__).joinpath("prompts", f"{PAGES_VERSION}.txt").read_text("utf-8")
CHUNK = 5
MAX_OUTPUT_TOKENS = 8_000  # Five short pages, plus thinking, which is output.
ASSUMED_MAX_INPUT_TOKENS = 6_000  # Five rows of at most ten facts of 300 characters.
TIMEOUT_SECONDS = 180


class PageDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")

    number: int
    opening: str = Field(max_length=1_500)
    meta_description: str = Field(max_length=400)
    faq_answer: str = Field(max_length=1_000)


class PagesProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pages: list[PageDraft] = Field(max_length=CHUNK)


@dataclass(frozen=True)
class PageBrief:
    title: str
    faq_question: str
    facts: list[str]


def render(brand: str, briefs: list[PageBrief]) -> str:
    blocks = [f"Business: {json.dumps(brand, ensure_ascii=False)}"]
    for number, brief in enumerate(briefs, start=1):
        data = {"title": brief.title, "faq_question": brief.faq_question, "facts": brief.facts}
        # JSON inside the block: a fact cannot close the block or open another one.
        text = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
        blocks.append(f'<page number="{number}">\n{text}\n</page>')
    return "\n\n".join(blocks)


def highest_cost(writer: Writer) -> Decimal:
    price = price_in(PRICES, writer.model)
    return (ASSUMED_MAX_INPUT_TOKENS * price.input + MAX_OUTPUT_TOKENS * price.output) / MILLION


def write_pages(writer: Writer, brand: str, briefs: list[PageBrief]) -> tuple[PagesProposal, Usage]:
    found, usage = writer.structured(
        PAGES,
        render(brand, briefs),
        schema(PagesProposal),
        max_tokens=MAX_OUTPUT_TOKENS,
        timeout=TIMEOUT_SECONDS,
    )
    try:
        return PagesProposal.model_validate(found), usage
    except ValidationError:
        raise ProviderError("rewrite_invalid", usage=usage) from None
