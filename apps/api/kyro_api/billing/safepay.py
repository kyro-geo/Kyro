"""Safepay for PKR payments, sandbox only (D-075, D-109, Q-017).

Read against Safepay's documentation and SDK READMEs of 22 December 2026
(safepay-docs.netlify.app, github.com/getsafepay/safepay-python). They settle the webhook header
(`X-SFPY-SIGNATURE`), its algorithm (HMAC-SHA512, hex), the event shape (`token` starting `evt_`,
`type`, `data.tracker`) and the tracker states (`TRACKER_ENDED` means paid).

Checked against the real sandbox on 23 December 2026 (D-109): the request that opens a payment, the
one-hour checkout token, the hosted page's address, and the shape of the reporter's answer. Not yet
seen: a real webhook, so whether its signature covers the raw body (the Python SDK) or a
re-serialised body (the docs sample) is open. Kyro checks the raw body, the stricter reading.

The adapter is off unless `SAFEPAY_ENABLED=true` and refuses live mode. A payment counts only after
Kyro reads its state from Safepay itself, never from the webhook's body or the return address.
"""

import hashlib
import hmac
import json
import re
from dataclasses import dataclass
from typing import Any, Literal
from urllib.parse import urlencode

import httpx2
import structlog

from kyro_api.billing.stripe import BillingNotReadyError, SignatureError
from kyro_api.settings import Settings

log = structlog.stdlib.get_logger(__name__)

SANDBOX = "https://sandbox.api.getsafepay.com"
TIMEOUT = httpx2.Timeout(20.0, connect=5.0)
MAX_BODY_BYTES = 256 * 1024
_HEX = re.compile(r"[0-9a-f]{128}")
_TOKEN = re.compile(r"(evt|track)_[A-Za-z0-9_-]{1,100}")

State = Literal["open", "paid", "failed", "reversed", "partial"]
# https://safepay-docs.netlify.app/concepts/tracker-states
_STATES: dict[str, State] = {
    "TRACKER_ENDED": "paid",
    "TRACKER_CANCELLED": "failed",
    "TRACKER_EXPIRED": "failed",
    "TRACKER_VOIDED": "failed",
    "TRACKER_REFUNDED": "reversed",
    "TRACKER_PARTIAL_REFUND": "partial",  # The team decides what it changes (runbook).
    "TRACKER_DISPUTED": "reversed",
    "TRACKER_REVERSED": "reversed",
}


class SafepayError(Exception):
    """`code` is safe to show and to log; Safepay's own message never is."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def check_ready(settings: Settings) -> None:
    if not settings.safepay_enabled:
        raise BillingNotReadyError("safepay_off")
    if settings.billing_live_mode:
        raise BillingNotReadyError("safepay_live_unverified")  # Sandbox only (D-075).
    if not (settings.safepay_api_key.get_secret_value()
            and settings.safepay_secret_key.get_secret_value()):  # fmt: skip
        raise BillingNotReadyError("safepay_not_configured")


def verify_signature(body: bytes, header: str | None, secret: str) -> None:
    """HMAC-SHA512 of the raw body with the endpoint's shared secret, as lowercase hex."""
    if not secret:
        raise SignatureError("no secret")
    if header is None or not _HEX.fullmatch(header.strip().lower()):
        raise SignatureError("bad header")
    expected = hmac.new(secret.encode(), body, hashlib.sha512).hexdigest()
    if not hmac.compare_digest(expected, header.strip().lower()):
        raise SignatureError("no match")


@dataclass(frozen=True)
class Event:
    id: str
    type: str
    tracker: str


def parse_event(body: bytes) -> Event:
    data = json.loads(body)
    if not isinstance(data, dict):
        raise ValueError("not an event")
    token, kind, inner = data.get("token"), data.get("type"), data.get("data")
    tracker = inner.get("tracker") if isinstance(inner, dict) else None
    if isinstance(tracker, dict):  # The overview page names `tracker.token`.
        tracker = tracker.get("token")
    if not (isinstance(token, str) and token.startswith("evt_") and _TOKEN.fullmatch(token)):
        raise ValueError("no event id")
    if not (
        isinstance(tracker, str) and tracker.startswith("track_") and _TOKEN.fullmatch(tracker)
    ):
        raise ValueError("no tracker")
    if not isinstance(kind, str) or len(kind) > 100:
        raise ValueError("no type")
    return Event(token, kind, tracker)


class SafepayClient:
    def __init__(self, settings: Settings, transport: httpx2.BaseTransport | None = None) -> None:
        check_ready(settings)
        self._api_key = settings.safepay_api_key.get_secret_value()
        self._secret = settings.safepay_secret_key.get_secret_value()
        self._http = httpx2.Client(base_url=SANDBOX, timeout=TIMEOUT, transport=transport)

    def _call(self, method: str, path: str, body: dict[str, Any] | None = None) -> Any:
        """The `data` of Safepay's answer."""
        try:
            headers = {"X-SFPY-MERCHANT-SECRET": self._secret}
            response = self._http.request(method, path, json=body, headers=headers)
        except httpx2.HTTPError:
            raise SafepayError("safepay_unreachable") from None
        if response.status_code >= 400:
            log.warning("safepay_refused", status=response.status_code, path=path.split("/")[1])
            raise SafepayError("safepay_refused_request")
        try:
            answer = response.json()
        except ValueError:
            raise SafepayError("safepay_bad_answer") from None
        if not isinstance(answer, dict):
            raise SafepayError("safepay_bad_answer")
        return answer.get("data")

    def _object(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        data = self._call(method, path, body)
        if not isinstance(data, dict):
            raise SafepayError("safepay_bad_answer")
        return data

    def create_tracker(self, amount_minor: int, order_id: str) -> str:
        """A payment session for `amount_minor` paisa ("the lowest denomination", per the Python
        SDK). Returns its `track_` token."""
        answer = self._object("POST", "/order/payments/v3/", {
            "merchant_api_key": self._api_key, "amount": amount_minor, "currency": "PKR",
            "intent": "CYBERSOURCE", "mode": "payment", "include_fees": False,
            "metadata": {"order_id": order_id},
        })  # fmt: skip
        tracker = answer.get("tracker")
        token = tracker.get("token") if isinstance(tracker, dict) else None
        if not (isinstance(token, str) and _TOKEN.fullmatch(token) and token.startswith("track_")):
            raise SafepayError("safepay_bad_answer")
        return token

    def checkout_url(self, tracker: str, redirect_url: str, cancel_url: str) -> str:
        """Safepay's hosted payment page. Its token lasts one hour, so each click makes a new one.
        Safepay adds `?tracker=` to `redirect_url`, which must have no query of its own."""
        token = self._call("POST", "/client/passport/v1/token")
        if not isinstance(token, str) or not token:
            raise SafepayError("safepay_bad_answer")
        query = urlencode({
            "tbt": token, "tracker": tracker, "environment": "sandbox", "source": "hosted",
            "redirect_url": redirect_url, "cancel_url": cancel_url,
        })  # fmt: skip
        return f"{SANDBOX}/embedded/?{query}"

    def state(self, tracker: str) -> tuple[State, int, str]:
        """The payment's state, amount in paisa and currency, read from Safepay itself."""
        if not _TOKEN.fullmatch(tracker):
            raise SafepayError("safepay_bad_tracker")
        answer = self._object("GET", f"/reporter/api/v1/payments/{tracker}")
        inner = answer.get("tracker")  # The SDK documents this level; the sandbox leaves it out.
        found: dict[str, Any] = inner if isinstance(inner, dict) else answer
        totals = found.get("purchase_totals")
        quote = totals.get("quote_amount") if isinstance(totals, dict) else None
        if found.get("token") != tracker or not isinstance(quote, dict):
            raise SafepayError("safepay_bad_answer")
        raw, amount, currency = found.get("state"), quote.get("amount"), quote.get("currency")
        if not isinstance(raw, str) or type(amount) is not int or not isinstance(currency, str):
            raise SafepayError("safepay_bad_answer")
        return _STATES.get(raw, "open"), amount, currency.upper()
