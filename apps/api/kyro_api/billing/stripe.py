"""Stripe for USD payments, in test mode only (FR-10.5, BR-18, D-074).

Plain HTTPS calls, like Kyro's other providers, so that tests run on recorded replies and CI never
reaches Stripe. Read against Stripe's documentation of 22 December 2026, API version
`2026-12-16.endive` (configuration: STRIPE_API_VERSION).

Live mode is refused: a `sk_live_` or `rk_live_` key works only with BILLING_LIVE_MODE=true, and a
test key never works with it. Every webhook must carry a valid signature, and its `livemode` must
match the configured mode.
"""

import hashlib
import hmac
import json
import re
import time
from dataclasses import dataclass
from typing import Any

import httpx2
import structlog

from kyro_api.settings import Settings

log = structlog.stdlib.get_logger(__name__)

API = "https://api.stripe.com"
TIMEOUT = httpx2.Timeout(20.0, connect=5.0)
TOLERANCE_SECONDS = 300  # The default of Stripe's own libraries.
MAX_BODY_BYTES = 512 * 1024
_LIVE_PREFIXES = ("sk_live_", "rk_live_", "sk_org_live_")
_TEST_PREFIXES = ("sk_test_", "rk_test_", "sk_org_test_")
_DIGITS = re.compile(r"[0-9]{1,12}")
_HEX = re.compile(r"[0-9a-f]{64}")


class BillingNotReadyError(Exception):
    """Billing cannot run with this configuration. `code` is safe to show and to log."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class SignatureError(Exception):
    """The webhook is not from Stripe, or is too old. Answered with 400 and logged."""


class StripeError(Exception):
    """A failure safe to show: `code` is ours, never Stripe's text."""

    def __init__(self, code: str, *, status: int = 502, declined: bool = False) -> None:
        super().__init__(code)
        self.code = code
        self.status = status
        self.declined = declined  # The card was declined: the customer can try another.


def check_mode(settings: Settings) -> bool:
    """The mode that billing runs in: True for live. Refuses a key of the other mode."""
    key = settings.stripe_secret_key.get_secret_value()
    if not key:
        raise BillingNotReadyError("stripe_not_configured")
    if key.startswith(_LIVE_PREFIXES):
        if not settings.billing_live_mode:
            # Never print the key, not even its end.
            log.error("stripe_live_key_refused")
            raise BillingNotReadyError("stripe_live_key_refused")
        return True
    if key.startswith(_TEST_PREFIXES):
        if settings.billing_live_mode:
            log.error("stripe_test_key_in_live_mode")
            raise BillingNotReadyError("stripe_mode_mismatch")
        return False
    raise BillingNotReadyError("stripe_key_unknown")


def _signatures(header: str) -> tuple[int, list[str]]:
    timestamp: int | None = None
    found: list[str] = []
    # Entries may come in any order, and unknown ones are ignored (v0, debug entries).
    for part in header.split(","):
        name, _, value = part.strip().partition("=")
        # ASCII digits and hex only: anything else can never match, and must not reach the
        # comparison, which refuses non-ASCII text with an error.
        if name == "t" and _DIGITS.fullmatch(value):
            timestamp = int(value)
        elif name == "v1" and _HEX.fullmatch(value):
            found.append(value)
    if timestamp is None or not found:
        raise SignatureError("malformed")
    return timestamp, found


def verify_signature(
    body: bytes, header: str | None, secret: str, *, now: float | None = None
) -> None:
    """Stripe signs `t.body` with HMAC-SHA256 and the endpoint's secret. During a secret roll there
    are several `v1` values; one valid value is enough."""
    if not secret:
        raise SignatureError("no_secret")
    if not header:
        raise SignatureError("missing")
    timestamp, candidates = _signatures(header)
    if abs((now or time.time()) - timestamp) > TOLERANCE_SECONDS:
        raise SignatureError("too_old")
    signed = str(timestamp).encode() + b"." + body
    expected = hmac.new(secret.encode(), signed, hashlib.sha256).hexdigest()
    if not any(hmac.compare_digest(expected, candidate) for candidate in candidates):
        raise SignatureError("mismatch")


@dataclass(frozen=True)
class Event:
    id: str
    type: str
    livemode: bool
    object: dict[str, Any]
    created: int  # Unix seconds. Stripe does not deliver events in order.


def parse_event(body: bytes) -> Event:
    """Only after verify_signature. Raises ValueError for a body that is not an event."""
    data = json.loads(body)
    if not isinstance(data, dict) or data.get("object") != "event":
        raise ValueError("not an event")
    obj = (data.get("data") or {}).get("object")
    if not (isinstance(data.get("id"), str) and isinstance(data.get("type"), str)):
        raise ValueError("event without id or type")
    if not isinstance(obj, dict) or not isinstance(data.get("livemode"), bool):
        raise ValueError("event without object or mode")
    return Event(data["id"], data["type"], data["livemode"], obj, int(data.get("created") or 0))


def _form(values: dict[str, Any], prefix: str = "") -> list[tuple[str, str]]:
    """Stripe's form encoding: nested keys as a[b][0][c]."""
    pairs: list[tuple[str, str]] = []
    for key, value in values.items():
        name = f"{prefix}[{key}]" if prefix else str(key)
        if value is None:
            continue
        if isinstance(value, dict):
            pairs.extend(_form(value, name))
        elif isinstance(value, list):
            for index, item in enumerate(value):
                if isinstance(item, dict):
                    pairs.extend(_form(item, f"{name}[{index}]"))
                else:
                    pairs.append((f"{name}[{index}]", str(item)))
        elif isinstance(value, bool):
            pairs.append((name, "true" if value else "false"))
        else:
            pairs.append((name, str(value)))
    return pairs


class StripeClient:
    def __init__(self, settings: Settings, *, transport: httpx2.BaseTransport | None = None):
        self.livemode = check_mode(settings)
        self._http = httpx2.Client(
            base_url=API,
            timeout=TIMEOUT,
            transport=transport,
            headers={
                "Authorization": f"Bearer {settings.stripe_secret_key.get_secret_value()}",
                "Stripe-Version": settings.stripe_api_version,
            },
        )

    def __repr__(self) -> str:  # Never print the key.
        return f"StripeClient(livemode={self.livemode})"

    def _call(
        self, method: str, path: str, values: dict[str, Any] | None = None, *, key: str | None
    ) -> dict[str, Any]:
        headers = {"Idempotency-Key": key} if key else {}
        try:
            if method == "GET":
                params: list[tuple[str, str | int | float | bool | None]] = list(
                    _form(values or {})
                )
                response = self._http.get(path, params=params, headers=headers)
            else:
                response = self._http.request(
                    method, path, data=dict(_form(values or {})), headers=headers
                )
        except httpx2.HTTPError:
            raise StripeError("stripe_unreachable") from None
        try:
            body = response.json()
        except ValueError:
            raise StripeError("stripe_bad_answer") from None
        if response.status_code >= 400:
            error = body.get("error") if isinstance(body, dict) else None
            kind = error.get("type") if isinstance(error, dict) else None
            # Stripe's message may repeat customer data: log only its type and code.
            log.warning(
                "stripe_refused",
                status=response.status_code,
                type=kind,
                code=error.get("code") if isinstance(error, dict) else None,
            )
            if kind == "card_error" or response.status_code == 402:
                raise StripeError("payment_declined", status=402, declined=True)
            if response.status_code == 429 or response.status_code >= 500:
                raise StripeError("stripe_error")
            raise StripeError("stripe_refused_request", status=502)
        if not isinstance(body, dict):
            raise StripeError("stripe_bad_answer")
        if body.get("livemode") not in (None, self.livemode):
            raise StripeError("stripe_mode_mismatch", status=500)
        return body

    def post(self, path: str, values: dict[str, Any], *, key: str) -> dict[str, Any]:
        """Every write carries an idempotency key, so a retry never charges twice."""
        return self._call("POST", path, values, key=key)

    def get(self, path: str, values: dict[str, Any] | None = None) -> dict[str, Any]:
        return self._call("GET", path, values, key=None)

    def delete(self, path: str, values: dict[str, Any] | None, *, key: str) -> dict[str, Any]:
        return self._call("DELETE", path, values, key=key)
