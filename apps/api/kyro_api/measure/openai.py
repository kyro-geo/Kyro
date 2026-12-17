"""OpenAI's Responses API over HTTP: one call, its errors and its cost.

Written from the official documentation read on 17 December 2026 (D-030).
"""

import random
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

import httpx2

URL = "https://api.openai.com/v1/responses"
TIMEOUT = httpx2.Timeout(120, connect=10)
ATTEMPTS = 3
MAX_WAIT_SECONDS = 30.0
MAX_CONTEXT_TOKENS = 128_000  # The limit of the web search tool for one step.
MILLION = Decimal(1_000_000)


@dataclass(frozen=True)
class Price:
    """US dollars for one million tokens, and for one search."""

    input: Decimal
    cached: Decimal
    cache_write: Decimal
    output: Decimal
    search: Decimal = Decimal("0.01")


# https://developers.openai.com/api/docs/pricing, read on 17 December 2026. A model that is not
# listed cannot be used, because its cost could not be limited.
PRICES = {
    "gpt-6-luna": Price(Decimal("0.10"), Decimal("0.01"), Decimal("0.125"), Decimal("0.50")),
}


@dataclass(frozen=True)
class Usage:
    model_id: str
    tokens_in: int = 0
    tokens_cached: int = 0
    tokens_out: int = 0
    searches: int = 0
    cost_usd: Decimal = Decimal(0)
    known: bool = True  # False: the provider did not say what it used, so assume the highest cost.


@dataclass(frozen=True)
class Reply:
    raw: dict[str, Any]
    usage: Usage


class ProviderError(Exception):
    """`code` is ours and safe to store. `usage` is set when the failed call still cost money."""

    def __init__(
        self,
        code: str,
        *,
        retry: bool = False,
        wait: float | None = None,
        usage: Usage | None = None,
        maybe_billed: bool = False,
    ) -> None:
        super().__init__(code)
        self.code = code
        self.retry = retry
        self.wait = wait
        self.usage = usage
        # The answer was lost on the way, but the provider may have produced and billed it.
        self.maybe_billed = maybe_billed


def price_of(model: str) -> Price:
    try:
        return PRICES[model]
    except KeyError:
        raise ProviderError("unknown_model_price") from None


def highest_cost(model: str, *, searches: int, max_output_tokens: int) -> Decimal:
    price = price_of(model)
    # After each search the model reads everything again.
    tokens_in = (searches + 1) * MAX_CONTEXT_TOKENS if searches else 20_000
    return (
        searches * price.search
        + tokens_in * max(price.input, price.cache_write) / MILLION
        + max_output_tokens * price.output / MILLION
    )


def usage_of(model: str, raw: dict[str, Any]) -> Usage:
    price = price_of(model)
    usage = raw.get("usage") or {}
    details = usage.get("input_tokens_details") or {}
    tokens_in = int(usage.get("input_tokens") or 0)
    cached = min(int(details.get("cached_tokens") or 0), tokens_in)
    written = min(int(details.get("cache_write_tokens") or 0), tokens_in - cached)
    tokens_out = int(usage.get("output_tokens") or 0)
    # "Search actions incur a tool call cost." Opening a page is not described as one.
    searches = sum(
        item.get("type") == "web_search_call"
        and (item.get("action") or {}).get("type", "search") == "search"
        for item in raw.get("output") or []
    )
    cost = (
        searches * price.search
        + (
            (tokens_in - cached - written) * price.input
            + cached * price.cached
            + written * price.cache_write
            + tokens_out * price.output
        )
        / MILLION
    )
    model_id = str(raw.get("model") or model)
    return Usage(model_id, tokens_in, cached, tokens_out, searches, cost, known=bool(usage))


class CircuitBreaker:
    """Stops calling a provider for a while after several failures in a row."""

    def __init__(
        self, limit: int = 5, pause: float = 60, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self._limit, self._pause, self._clock = limit, pause, clock
        self._failures = 0
        self._closed_until = 0.0

    def check(self) -> None:
        if self._clock() < self._closed_until:
            raise ProviderError("circuit_open")

    def record(self, ok: bool) -> None:
        self._failures = 0 if ok else self._failures + 1
        if self._failures >= self._limit:
            self._closed_until = self._clock() + self._pause
            self._failures = 0


class OpenAI:
    def __init__(
        self,
        api_key: str,
        *,
        transport: httpx2.BaseTransport | None = None,
        breaker: CircuitBreaker | None = None,
    ) -> None:
        self._client = httpx2.Client(
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=TIMEOUT,
            transport=transport,
            trust_env=False,
        )
        self._breaker = breaker or CircuitBreaker()

    def respond(self, payload: dict[str, Any]) -> Reply:
        """One attempt. The caller reserves the money before each one."""
        self._breaker.check()
        try:
            reply = self._send(payload)
        except ProviderError as error:
            # A refused request says nothing about the provider's health.
            if error.retry:
                self._breaker.record(ok=False)
            raise
        self._breaker.record(ok=True)
        return reply

    def _send(self, payload: dict[str, Any]) -> Reply:
        try:
            response = self._client.post(URL, json=payload)
        except (httpx2.ConnectError, httpx2.ConnectTimeout):
            raise ProviderError("provider_unreachable", retry=True) from None
        except httpx2.TimeoutException:
            raise ProviderError("provider_timeout", retry=True, maybe_billed=True) from None
        except httpx2.HTTPError:
            raise ProviderError("provider_connection", retry=True, maybe_billed=True) from None
        if response.status_code != 200:
            raise _status_error(response)
        try:
            raw = _storable(response.json())
        except ValueError:
            raw = None
        if not isinstance(raw, dict):
            raise ProviderError("provider_bad_answer", retry=True, maybe_billed=True)
        usage = usage_of(payload["model"], raw)
        status = raw.get("status")
        if status != "completed":
            reason = (raw.get("incomplete_details") or {}).get("reason")
            # Half an answer would look like one that does not name the business.
            code = "answer_cut_short" if reason == "max_output_tokens" else "answer_incomplete"
            raise ProviderError(code, retry=status == "failed", usage=usage)
        return Reply(raw, usage)


def _storable(value: Any) -> Any:
    """Postgres refuses these characters, and an answer that cannot be stored is paid for in vain.
    Each gives way to one other character, so the positions of the notes stay right."""
    if isinstance(value, str):
        return _UNSTORABLE.sub("\ufffd", value)
    if isinstance(value, list):
        return [_storable(item) for item in value]
    if isinstance(value, dict):
        return {_storable(key): _storable(item) for key, item in value.items()}
    return value


_UNSTORABLE = re.compile("[\x00\ud800-\udfff]")


def _status_error(response: httpx2.Response) -> ProviderError:
    status = response.status_code
    try:
        code = str((response.json().get("error") or {}).get("code") or "")
    except (ValueError, AttributeError):
        code = ""
    if status in (401, 403):
        return ProviderError("provider_access_denied")
    if status == 429 and code not in ("", "rate_limit_exceeded", "slow_down"):
        return ProviderError("provider_quota")  # Waiting does not help: the team must act.
    if status == 429:
        return ProviderError("provider_rate_limit", retry=True, wait=_wait(response))
    if status >= 500:
        # 503 means overloaded. After the others, an answer may have been made and billed.
        return ProviderError(
            "provider_error", retry=True, wait=_wait(response), maybe_billed=status != 503
        )
    return ProviderError("provider_refused_request")


def _wait(response: httpx2.Response) -> float | None:
    try:
        return max(0.0, float(response.headers.get("retry-after", "")))
    except ValueError:
        return None


def backoff(attempt: int, error: ProviderError) -> float:
    """Seconds before the next attempt: what the provider asks, or a growing random time."""
    if error.wait is not None:
        return min(error.wait, MAX_WAIT_SECONDS)
    return min(2.0**attempt, MAX_WAIT_SECONDS) * random.uniform(0.5, 1)  # noqa: S311 - not a secret


def output_text(raw: dict[str, Any]) -> tuple[str, list[dict[str, Any]]]:
    """The text of the answer, with its notes placed against that text."""
    text, notes = "", []
    for item in raw.get("output") or []:
        if item.get("type") != "message":
            continue
        for part in item.get("content") or []:
            if part.get("type") != "output_text":
                continue
            shift = len(text)
            text += part.get("text") or ""
            for note in part.get("annotations") or []:
                moved = {key: note[key] + shift for key in ("start_index", "end_index")
                         if isinstance(note.get(key), int)}  # fmt: skip
                notes.append(note | moved)
            text += "\n"
    return text.rstrip(), notes
