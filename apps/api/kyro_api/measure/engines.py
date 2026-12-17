"""One thin adapter for each assistant, with the same result (FR-2.6)."""

import re
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Protocol
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from kyro_api.measure.openai import (
    OpenAI,
    ProviderError,
    Usage,
    highest_cost,
    output_text,
    price_of,
)

MAX_SEARCHES = 3
MAX_OUTPUT_TOKENS = 4_000


@dataclass(frozen=True)
class Market:
    country: str | None = None  # ISO 3166-1 alpha-2
    city: str | None = None


@dataclass(frozen=True)
class Citation:
    url: str
    title: str
    domain: str


@dataclass(frozen=True)
class Answer:
    """`names_text` is the text without its links: a source is not a recommendation."""

    text: str
    names_text: str
    citations: list[Citation]
    raw: dict[str, Any]
    usage: Usage
    # Gemini only: Google's snippet that must be shown with the answer (D-041).
    search_suggestions: str | None = None


class Engine(Protocol):
    id: str
    provider: str
    model: str

    @property
    def highest_cost(self) -> Decimal: ...

    def ask(self, question: str, market: Market) -> Answer:
        """One attempt, or ProviderError."""
        ...


class ChatGPT:
    """OpenAI's API with web search. Not the ChatGPT app: its answers can differ."""

    id = "chatgpt"
    provider = "openai"

    def __init__(self, client: OpenAI, model: str) -> None:
        price_of(model)
        self._client = client
        self.model = model

    @property
    def highest_cost(self) -> Decimal:
        return highest_cost(self.model, searches=MAX_SEARCHES, max_output_tokens=MAX_OUTPUT_TOKENS)

    def ask(self, question: str, market: Market) -> Answer:
        search: dict[str, Any] = {"type": "web_search", "search_context_size": "medium"}
        place = {"country": market.country, "city": market.city}
        if any(place.values()):
            known = {key: value for key, value in place.items() if value}
            search["user_location"] = {"type": "approximate", **known}
        reply = self._client.respond(
            {
                "model": self.model,
                "input": question,
                "tools": [search],
                # Without a search the answer would come from memory and have no sources.
                "tool_choice": "required",
                "max_tool_calls": MAX_SEARCHES,
                "max_output_tokens": MAX_OUTPUT_TOKENS,
                "reasoning": {"effort": "low"},
                "include": ["web_search_call.action.sources"],
                "store": False,
            }
        )
        text, notes = output_text(reply.raw)
        if not text.strip():
            raise ProviderError("answer_empty", usage=reply.usage)
        if not any(i.get("type") == "web_search_call" for i in reply.raw.get("output") or []):
            raise ProviderError("answer_without_search", retry=True, usage=reply.usage)
        links = [note for note in notes if note.get("type") == "url_citation"]
        return Answer(
            text=text.replace("\x00", ""),
            names_text=without_links(text, links),
            citations=citations(links),
            raw=reply.raw,
            usage=reply.usage,
        )


def without_links(text: str, notes: list[dict[str, Any]]) -> str:
    spans = sorted(
        (
            (note["start_index"], note["end_index"])
            for note in notes
            if isinstance(note.get("start_index"), int) and isinstance(note.get("end_index"), int)
        ),
        reverse=True,
    )
    for start, end in spans:
        # Some notes mark the sentence that the source supports. Only links are taken out.
        if 0 <= start < end <= len(text) and _LINK.search(text[start:end]):
            text = text[:start] + _LINK.sub(" ", text[start:end]) + text[end:]
    # Links that no note covers: keep the words of "[Name](address)", drop "([site](address))".
    text = re.sub(r"\(\s*\[[^\]]*\]\([^)\s]*\)\s*\)", " ", text)
    text = re.sub(r"\[([^\]]*)\]\([^)\s]*\)", r"\1", text)
    return re.sub(r"https?://\S+", " ", text)


_LINK = re.compile(r"\(?\[[^\]]*\]\([^)\s]*\)\)?|https?://\S+")


def citations(notes: list[dict[str, Any]]) -> list[Citation]:
    """Each address once, in order of appearance."""
    found: dict[str, Citation] = {}
    for note in notes:
        url = clean_source(str(note.get("url") or ""))
        if url and url not in found:
            domain = (urlsplit(url).hostname or "").removeprefix("www.")
            found[url] = Citation(url, " ".join(str(note.get("title") or "").split()), domain)
    return list(found.values())


def clean_source(url: str) -> str | None:
    """Without the mark that the assistant adds, and only web addresses: they become links."""
    try:
        parts = urlsplit(url.strip())
        if parts.scheme not in ("http", "https") or not parts.hostname:
            return None
        query = [
            (key, value)
            for key, value in parse_qsl(parts.query, keep_blank_values=True)
            if (key, value) not in (("utm_source", "openai"), ("utm_source", "chatgpt.com"))
        ]
    except ValueError:
        return None
    if len(query) == len(parse_qsl(parts.query, keep_blank_values=True)):
        return url.strip()
    return urlunsplit(parts._replace(query=urlencode(query)))
