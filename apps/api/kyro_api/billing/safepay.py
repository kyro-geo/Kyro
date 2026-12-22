"""Safepay for PKR payments, sandbox only. UNVERIFIED (D-075, Q-017).

Read against Safepay's documentation and SDK READMEs of 22 December 2026
(safepay-docs.netlify.app, github.com/getsafepay/safepay-python). They settle the webhook header
(`X-SFPY-SIGNATURE`), its algorithm (HMAC-SHA512, hex), the event shape (`token` starting `evt_`,
`type`, `data.tracker`) and the tracker states (`TRACKER_ENDED` means paid). They do not settle:
- whether the signature covers the raw body (the Python SDK) or a re-serialised body (the docs
  sample). Kyro checks the raw body, the stricter reading;
- the full request of `POST /order/payments/v3/` and the reporter path used to read a payment;
- the hosted checkout URL, so the PKR checkout stays closed on screen.

So the adapter is off (`SAFEPAY_ENABLED=false`) and refuses live mode. A payment counts only after
Kyro reads its state from Safepay itself, never from the webhook's body.
"""

import hashlib
import hmac
import json
import re
from dataclasses import dataclass
from typing import Any, Literal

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
        self._secret = settings.safepay_secret_key.get_secret_value()
        self._http = httpx2.Client(base_url=SANDBOX, timeout=TIMEOUT, transport=transport)

    def _call(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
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
        inner = answer.get("data")
        return inner if isinstance(inner, dict) else answer

    def create_tracker(self, amount_minor: int, order_id: str) -> str:
        """A payment session for `amount_minor` paisa ("the lowest denomination", per the Python
        SDK; to confirm in the sandbox, Q-017). Returns its `track_` token."""
        answer = self._call("POST", "/order/payments/v3/", {
            "amount": amount_minor, "currency": "PKR", "intent": "CYBERSOURCE",
            "mode": "payment", "metadata": {"order_id": order_id},
        })  # fmt: skip
        tracker = answer.get("tracker")
        token = tracker.get("token") if isinstance(tracker, dict) else None
        if not (isinstance(token, str) and _TOKEN.fullmatch(token) and token.startswith("track_")):
            raise SafepayError("safepay_bad_answer")
        return token

    def state(self, tracker: str) -> tuple[State, int, str]:
        """The payment's state, amount in paisa and currency, read from Safepay itself."""
        if not _TOKEN.fullmatch(tracker):
            raise SafepayError("safepay_bad_tracker")
        answer = self._call("GET", f"/reporter/api/v1/payments/{tracker}")
        inner = answer.get("tracker")
        found: dict[str, Any] = inner if isinstance(inner, dict) else answer
        raw = found.get("state")
        amount = found.get("amount")
        currency = found.get("currency")
        if not isinstance(raw, str) or type(amount) is not int or not isinstance(currency, str):
            raise SafepayError("safepay_bad_answer")
        return _STATES.get(raw, "open"), amount, currency.upper()
