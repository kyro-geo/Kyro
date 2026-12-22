"""The article the writing model proposes, and the one call that asks for it (FR-5.2, BR-7,
D-061, D-086). The model only proposes: `review` runs every passage through the fact guard
before anyone sees it, and the text is stored as Markdown text, never run or published."""

from decimal import Decimal
from importlib.resources import files

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from kyro_api.blog.pack import ArticlePack
from kyro_api.improve.writer import PRICES, Writer, schema
from kyro_api.measure.provider import MILLION, ProviderError, Usage, price_in

ARTICLE_VERSION = "article.v1"
ARTICLE = files(__package__).joinpath("prompts", f"{ARTICLE_VERSION}.txt").read_text("utf-8")
MAX_OUTPUT_TOKENS = 16_000  # An article of about 1,500 words, plus thinking, which is output.
# A whole article can take minutes; under the worker's 900 s time limit.
TIMEOUT_SECONDS = 600
ASSUMED_MAX_INPUT_TOKENS = 12_000  # 60 facts of at most 500 characters, and the brief.
MAX_SECTIONS = 6
MAX_PARAGRAPHS = 4
MAX_FAQS = 4


class Paragraph(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(max_length=1_500)
    evidence: list[str] = Field(max_length=20)


class Section(BaseModel):
    model_config = ConfigDict(extra="forbid")

    heading: str = Field(max_length=150)
    paragraphs: list[Paragraph] = Field(min_length=1, max_length=MAX_PARAGRAPHS)


class Faq(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(max_length=300)
    answer: str = Field(max_length=1_500)
    evidence: list[str] = Field(max_length=20)


class Seo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    meta_title: str = Field(max_length=200)
    meta_description: str = Field(max_length=400)
    slug: str = Field(max_length=200)
    focus_keyword: str = Field(max_length=100)
    og_title: str = Field(max_length=200)
    og_description: str = Field(max_length=400)


class ArticleProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(max_length=200)
    summary: str = Field(max_length=1_500)
    sections: list[Section] = Field(min_length=1, max_length=MAX_SECTIONS)
    faqs: list[Faq] = Field(max_length=MAX_FAQS)
    seo: Seo


def highest_cost(writer: Writer) -> Decimal:
    """What the spend guard holds before the call: the most this call can cost."""
    price = price_in(PRICES, writer.model)
    return (ASSUMED_MAX_INPUT_TOKENS * price.input + MAX_OUTPUT_TOKENS * price.output) / MILLION


def write_article(writer: Writer, pack: ArticlePack) -> tuple[ArticleProposal, Usage]:
    found, usage = writer.structured(
        ARTICLE,
        pack.render(),
        schema(ArticleProposal),
        max_tokens=MAX_OUTPUT_TOKENS,
        timeout=TIMEOUT_SECONDS,
    )
    try:
        return ArticleProposal.model_validate(found), usage
    except ValidationError:
        raise ProviderError("rewrite_invalid", usage=usage) from None
