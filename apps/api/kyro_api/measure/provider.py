"""What every engine's API has in common: one HTTP call, its errors, its cost and a circuit breaker.

Each adapter only builds its request and reads its reply (FR-2.6, NFR-6, NFR-15).
"""

import logging
import random
import re
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

import httpx2

TIMEOUT = httpx2.Timeout(120, connect=10)
ATTEMPTS = 3
MAX_WAIT_SECONDS = 30.0
MILLION = Decimal(1_000_000)
# The provider turned the request away before doing any work, so asking again with another key
# cannot be billed twice. A 400 is here because Anthropic also answers it for an empty balance or
# a spend limit; a request that is itself wrong is refused again, for free.
REFUSED_UNBILLED = frozenset(
    {
        "provider_access_denied",
        "provider_quota",
        "provider_rate_limit",
        "provider_refused_request",
    }
)

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Price:
    """US dollars for one million tokens, and for one search."""

    input: Decimal
    cached: Decimal
    cache_write: Decimal
    output: Decimal
    search: Decimal = Decimal("0.01")


@dataclass(frozen=True)
class Usage:
    model_id: str
    tokens_in: int = 0
    tokens_cached: int = 0
    tokens_out: int = 0
    searches: int = 0
    cost_usd: Decimal = Decimal(0)
    known: bool = True  # False: the provider did not say what it used, so assume the highest cost.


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


def price_in(prices: Mapping[str, Price], model: str) -> Price:
    """A model that is not listed cannot be used, because its cost could not be limited."""
    try:
        return prices[model]
    except KeyError:
        raise ProviderError("unknown_model_price") from None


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


def is_rate_limit(body: Any) -> bool:
    """For a 429: True when waiting helps, False when the account's quota or money is used up."""
    error = body.get("error") if isinstance(body, dict) else None
    code = str((error or {}).get("code") or "") if isinstance(error, dict) else ""
    return code in ("", "rate_limit_exceeded", "slow_down")


class JsonApi:
    """One provider's HTTP API: POST a JSON body, get a JSON object back, or a ProviderError."""

    def __init__(
        self,
        url: str,
        headers: Mapping[str, str],
        *,
        transport: httpx2.BaseTransport | None = None,
        breaker: CircuitBreaker | None = None,
        rate_limited: Callable[[Any], bool] = is_rate_limit,
        backup_headers: Mapping[str, str] | None = None,
    ) -> None:
        """`backup_headers` replace the same names in `headers` when the provider refuses the
        first key (D-112). The key that worked last is used until it is refused in turn."""
        self.url = url
        self._keys: list[dict[str, str]] = [{}, dict(backup_headers)] if backup_headers else [{}]
        self._key = 0
        self._client = httpx2.Client(
            headers=dict(headers), timeout=TIMEOUT, transport=transport, trust_env=False
        )
        self._breaker = breaker or CircuitBreaker()
        self._rate_limited = rate_limited

    def post(
        self, payload: dict[str, Any] | list[Any], *, timeout: float | None = None
    ) -> dict[str, Any]:
        """One attempt. The caller reserves the money before each one. `timeout` (seconds) is
        for calls known to take longer than the default, such as a whole article."""
        self._breaker.check()
        try:
            raw = self._send_with_any_key(payload, timeout)
        except ProviderError as error:
            # A refused request says nothing about the provider's health.
            if error.retry:
                self._breaker.record(ok=False)
            raise
        self._breaker.record(ok=True)
        return raw

    def _send_with_any_key(
        self, payload: dict[str, Any] | list[Any], timeout: float | None
    ) -> dict[str, Any]:
        first = self._key
        refused: ProviderError | None = None
        for step in range(len(self._keys)):
            key = (first + step) % len(self._keys)
            try:
                raw = self._send(payload, timeout, self._keys[key])
            except ProviderError as error:
                if error.code not in REFUSED_UNBILLED:
                    raise
                # When every key is refused, report the refusal that waiting can solve.
                if refused is None or (error.retry and not refused.retry):
                    refused = error
                continue
            if key != first:
                self._key = key
                # Never the key itself, only which one.
                log.warning(
                    "provider key %d refused (%s), now using key %d",
                    first + 1, refused.code if refused else "", key + 1,
                )  # fmt: skip
            return raw
        assert refused is not None  # noqa: S101 - there is always at least one key
        raise refused

    def _send(
        self, payload: dict[str, Any] | list[Any], timeout: float | None, headers: dict[str, str]
    ) -> dict[str, Any]:
        extra: dict[str, Any] = {"timeout": httpx2.Timeout(timeout, connect=10)} if timeout else {}
        if headers:
            extra["headers"] = headers
        try:
            response = self._client.post(self.url, json=payload, **extra)
        except (httpx2.ConnectError, httpx2.ConnectTimeout):
            raise ProviderError("provider_unreachable", retry=True) from None
        except httpx2.TimeoutException:
            raise ProviderError("provider_timeout", retry=True, maybe_billed=True) from None
        except httpx2.HTTPError:
            raise ProviderError("provider_connection", retry=True, maybe_billed=True) from None
        if response.status_code != 200:
            raise status_error(response, self._rate_limited)
        try:
            raw = storable(response.json())
        except ValueError:
            raw = None
        if not isinstance(raw, dict):
            raise ProviderError("provider_bad_answer", retry=True, maybe_billed=True)
        return raw


def storable(value: Any) -> Any:
    """Postgres refuses these characters, and an answer that cannot be stored is paid for in vain.
    Each gives way to one other character, so the positions of the notes stay right."""
    if isinstance(value, str):
        return _UNSTORABLE.sub("�", value)
    if isinstance(value, list):
        return [storable(item) for item in value]
    if isinstance(value, dict):
        return {storable(key): storable(item) for key, item in value.items()}
    return value


_UNSTORABLE = re.compile("[\x00\ud800-\udfff]")


def status_error(
    response: httpx2.Response, rate_limited: Callable[[Any], bool] = is_rate_limit
) -> ProviderError:
    status = response.status_code
    try:
        body = response.json()
    except ValueError:
        body = None
    if status in (401, 403):
        return ProviderError("provider_access_denied")
    if status == 402 or (status == 429 and not rate_limited(body)):
        return ProviderError("provider_quota")  # Waiting does not help: the team must act.
    if status == 429:
        return ProviderError("provider_rate_limit", retry=True, wait=_wait(response))
    if status >= 500:
        # 503 and 529 mean overloaded. After the others, an answer may have been made and billed.
        return ProviderError(
            "provider_error",
            retry=True,
            wait=_wait(response),
            maybe_billed=status not in (503, 529),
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


def text_and_notes(
    parts: list[tuple[str, list[dict[str, Any]]]], *, byte_offsets: bool = False
) -> tuple[str, list[dict[str, Any]]]:
    """Joins the text parts of an answer, one per line, and moves each note's positions onto the
    joined text. Some providers count positions in UTF-8 bytes; they become characters here."""
    text, notes = "", []
    for part, part_notes in parts:
        shift = len(text)
        encoded = part.encode("utf-8") if byte_offsets else b""
        for note in part_notes:
            moved = {}
            for key in ("start_index", "end_index"):
                value = note.get(key)
                if isinstance(value, int) and not isinstance(value, bool):
                    if byte_offsets:
                        value = len(encoded[: max(0, value)].decode("utf-8", errors="ignore"))
                    moved[key] = value + shift
            notes.append(note | moved)
        text += part + "\n"
    return text.rstrip(), notes
