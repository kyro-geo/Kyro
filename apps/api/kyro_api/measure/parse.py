"""Reads an answer: which businesses it names, in which order, and how it speaks of the customer's.

A model proposes; the text decides. A name or quotation that is not in the answer is dropped, and
whether the customer is named never depends on the model (FR-2.7, Algorithm 1).
"""

import json
from dataclasses import dataclass
from decimal import Decimal
from importlib.resources import files
from typing import Literal

from pydantic import BaseModel, ValidationError

from kyro_api.measure.engines import Citation
from kyro_api.measure.openai import (
    OpenAI,
    ProviderError,
    Usage,
    highest_cost,
    output_text,
    storable,
)
from kyro_api.measure.score import Sentiment
from kyro_api.text import fold, position

PARSER_VERSION = "read_answer.v1"
PROMPT = files(__package__).joinpath("prompts", f"{PARSER_VERSION}.txt").read_text("utf-8")
MAX_OUTPUT_TOKENS = 2_000
MAX_ANSWER_CHARACTERS = 40_000
MAX_BUSINESSES = 30


@dataclass(frozen=True)
class Brand:
    name: str
    domain: str
    aliases: tuple[str, ...] = ()

    @property
    def names(self) -> tuple[str, ...]:
        return (self.name, *self.aliases, self.domain)


@dataclass(frozen=True)
class Mention:
    name: str
    is_own: bool
    rank: int
    sentiment: Sentiment | None = None


class Reading(BaseModel):
    businesses: list[str]
    sentiment: Literal["promoted", "neutral", "caveated", "negative", "absent"]
    quote: str


SCHEMA = {
    "type": "object",
    "properties": {
        "businesses": {"type": "array", "items": {"type": "string"}},
        "sentiment": {
            "type": "string",
            "enum": ["promoted", "neutral", "caveated", "negative", "absent"],
        },
        "quote": {"type": "string"},
    },
    "required": ["businesses", "sentiment", "quote"],
    "additionalProperties": False,
}


class Reader:
    provider = "openai"

    def __init__(self, client: OpenAI, model: str) -> None:
        self._client = client
        self.model = model

    @property
    def highest_cost(self) -> Decimal:
        return highest_cost(self.model, searches=0, max_output_tokens=MAX_OUTPUT_TOKENS)

    def read(self, question: str, names_text: str, brand: Brand) -> tuple[Reading, Usage]:
        """One attempt, or ProviderError."""
        aliases = ", ".join(brand.names[1:])
        reply = self._client.respond(
            {
                "model": self.model,
                "instructions": PROMPT.format(name=brand.name, aliases=aliases),
                "input": f"<question>\n{_data(question)}\n</question>\n"
                f"<answer>\n{_data(names_text[:MAX_ANSWER_CHARACTERS])}\n</answer>",
                "text": {
                    "format": {
                        "type": "json_schema",
                        "name": "reading",
                        "strict": True,
                        "schema": SCHEMA,
                    }
                },
                "max_output_tokens": MAX_OUTPUT_TOKENS,
                "reasoning": {"effort": "low"},
                "store": False,
            }
        )
        text, _ = output_text(reply.raw)
        try:
            reading = Reading.model_validate(storable(json.loads(text)))
        except (ValueError, ValidationError):
            raise ProviderError("reading_invalid", retry=True, usage=reply.usage) from None
        if any(
            found.is_own and not found.sentiment for found in mentions(names_text, reading, brand)
        ):
            # Without a tone that the answer supports, the week would have no score for ever.
            raise ProviderError("reading_without_tone", retry=True, usage=reply.usage)
        return reading, reply.usage


def _data(text: str) -> str:
    """The text cannot close its own tag."""
    return text.replace("<", "\u2039").replace(">", "\u203a")


def mentions(names_text: str, reading: Reading, brand: Brand) -> list[Mention]:
    """Businesses in order of appearance. Rank 1 is the first one named."""
    text = fold(names_text)
    own = {fold(name) for name in brand.names if fold(name)}
    places: dict[str, tuple[int, str]] = {}
    for name in reading.businesses[:MAX_BUSINESSES]:
        key, place = fold(name), position(text, name)
        if place is not None and key not in own and key not in places:
            places[key] = (place, " ".join(name.split())[:200])
    own_place = min(
        (place for name in own if (place := position(text, name)) is not None), default=None
    )
    ordered = [(place, name, False) for place, name in places.values()]
    if own_place is not None:
        ordered.append((own_place, brand.name, True))
    ordered.sort(key=lambda item: (item[0], not item[2]))
    sentiment = _sentiment(text, reading)
    return [
        Mention(name, is_own, rank, sentiment if is_own else None)
        for rank, (_, name, is_own) in enumerate(ordered, 1)
    ]


def _sentiment(folded_text: str, reading: Reading) -> Sentiment | None:
    """Unknown, not neutral, when the model gives no quotation that is in the answer."""
    if reading.sentiment == "absent" or position(folded_text, reading.quote) is None:
        return None
    return reading.sentiment


def is_own_source(citation: Citation, brand: Brand) -> bool:
    return citation.domain == brand.domain or citation.domain.endswith(f".{brand.domain}")
