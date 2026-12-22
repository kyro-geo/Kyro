"""The Stripe adapter without Stripe (FR-10.5, D-074): signatures, the live-key guard, the form
encoding and how refusals are reported. Nothing here reaches the network."""

import hashlib
import hmac
import json
import time
from typing import Any

import httpx2
import pytest
from kyro_api.billing.stripe import (
    BillingNotReadyError,
    SignatureError,
    StripeClient,
    StripeError,
    _form,
    check_mode,
    parse_event,
    verify_signature,
)
from kyro_api.settings import Settings
from pydantic import SecretStr

SECRET = "whsec_test_secret"  # noqa: S105 - not a real secret
BODY = (
    b'{"id":"evt_1","object":"event","type":"invoice.paid","livemode":false,"created":1,'
    b'"data":{"object":{"id":"in_1"}}}'
)


def sign(body: bytes, secret: str = SECRET, at: int | None = None) -> str:
    at = at or int(time.time())
    digest = hmac.new(secret.encode(), f"{at}.".encode() + body, hashlib.sha256).hexdigest()
    return f"t={at},v1={digest}"


def settings(key: str, live: bool = False) -> Settings:
    return Settings(_env_file=None, stripe_secret_key=SecretStr(key), billing_live_mode=live)


# Signatures --------------------------------------------------------------------------------


def test_a_valid_signature_passes() -> None:
    verify_signature(BODY, sign(BODY), SECRET)


def test_any_v1_of_a_secret_roll_passes_and_unknown_entries_are_ignored() -> None:
    at = int(time.time())
    good = sign(BODY, at=at).split("v1=")[1]
    verify_signature(BODY, f"v0=abc,t={at},v1={'0' * 64},secret=x,v1={good}", SECRET)


@pytest.mark.parametrize(
    "header",
    [
        None,
        "",
        "t=123",
        "v1=abc",
        "t=abc,v1=abc",
    ],
)
def test_a_missing_or_malformed_header_is_refused(header: str | None) -> None:
    with pytest.raises(SignatureError):
        verify_signature(BODY, header, SECRET)


def test_a_changed_body_is_refused() -> None:
    with pytest.raises(SignatureError, match="mismatch"):
        verify_signature(BODY.replace(b"in_1", b"in_2"), sign(BODY), SECRET)


def test_another_secret_is_refused() -> None:
    with pytest.raises(SignatureError, match="mismatch"):
        verify_signature(BODY, sign(BODY, "whsec_other"), SECRET)


def test_an_old_or_future_signature_is_refused() -> None:
    now = time.time()
    with pytest.raises(SignatureError, match="too_old"):
        verify_signature(BODY, sign(BODY, at=int(now) - 301), SECRET, now=now)
    with pytest.raises(SignatureError, match="too_old"):
        verify_signature(BODY, sign(BODY, at=int(now) + 301), SECRET, now=now)
    verify_signature(BODY, sign(BODY, at=int(now) - 299), SECRET, now=now)


def test_no_secret_refuses_everything() -> None:
    with pytest.raises(SignatureError):
        verify_signature(BODY, sign(BODY, ""), "")


def test_an_event_is_parsed_and_a_non_event_is_refused() -> None:
    event = parse_event(BODY)
    assert (event.id, event.type, event.livemode, event.object) == (
        "evt_1",
        "invoice.paid",
        False,
        {"id": "in_1"},
    )
    for bad in (b"[]", b'{"object":"charge"}', b'{"object":"event","id":"e","type":"t"}'):
        with pytest.raises(ValueError, match="event"):
            parse_event(bad)


# The live-key guard ------------------------------------------------------------------------


def test_a_test_key_runs_in_test_mode() -> None:
    assert check_mode(settings("sk_test_abc")) is False
    assert check_mode(settings("rk_test_abc")) is False


@pytest.mark.parametrize("key", ["sk_live_abc", "rk_live_abc", "sk_org_live_abc"])
def test_a_live_key_is_refused_without_the_live_flag(key: str) -> None:
    with pytest.raises(BillingNotReadyError, match="stripe_live_key_refused"):
        check_mode(settings(key))
    with pytest.raises(BillingNotReadyError):
        StripeClient(settings(key))


def test_the_live_flag_needs_a_live_key() -> None:
    with pytest.raises(BillingNotReadyError, match="stripe_mode_mismatch"):
        check_mode(settings("sk_test_abc", live=True))
    assert check_mode(settings("sk_live_abc", live=True)) is True


def test_no_key_or_an_unknown_key_is_not_ready() -> None:
    with pytest.raises(BillingNotReadyError, match="stripe_not_configured"):
        check_mode(settings(""))
    with pytest.raises(BillingNotReadyError, match="stripe_key_unknown"):
        check_mode(settings("pk_test_abc"))


def test_the_live_flag_is_off_by_default() -> None:
    assert Settings(_env_file=None).billing_live_mode is False


# Calls -------------------------------------------------------------------------------------


def test_nested_values_use_stripes_form_encoding() -> None:
    assert _form(
        {
            "mode": "subscription",
            "line_items": [{"price": "price_1", "quantity": 1}],
            "metadata": {"user_id": "u"},
            "automatic_tax": {"enabled": False},
            "customer": None,
        }
    ) == [
        ("mode", "subscription"),
        ("line_items[0][price]", "price_1"),
        ("line_items[0][quantity]", "1"),
        ("metadata[user_id]", "u"),
        ("automatic_tax[enabled]", "false"),
    ]


def client(reply: Any, status: int = 200, seen: list[httpx2.Request] | None = None) -> StripeClient:
    def answer(request: httpx2.Request) -> httpx2.Response:
        if seen is not None:
            seen.append(request)
        return httpx2.Response(status, json=reply)

    return StripeClient(settings("sk_test_abc"), transport=httpx2.MockTransport(answer))


def test_a_write_sends_the_version_and_an_idempotency_key() -> None:
    seen: list[httpx2.Request] = []
    body = client({"id": "cs_1", "livemode": False}, seen=seen).post(
        "/v1/checkout/sessions", {"mode": "payment"}, key="k-1"
    )
    assert body["id"] == "cs_1"
    request = seen[0]
    assert request.headers["idempotency-key"] == "k-1"
    assert request.headers["stripe-version"] == "2026-12-16.endive"
    assert request.headers["authorization"] == "Bearer sk_test_abc"
    assert request.content == b"mode=payment"
    assert "sk_test_abc" not in repr(client({}))


def test_a_declined_card_is_a_402_and_stripes_text_is_never_kept() -> None:
    reply = {"error": {"type": "card_error", "code": "card_declined", "message": "Jo's card"}}
    with pytest.raises(StripeError) as caught:
        client(reply, 402).post("/v1/subscriptions/sub_1", {}, key="k")
    assert (caught.value.code, caught.value.status, caught.value.declined) == (
        "payment_declined",
        402,
        True,
    )
    assert "Jo" not in str(caught.value)


@pytest.mark.parametrize(("status", "code"), [(500, "stripe_error"), (429, "stripe_error"),
                                              (400, "stripe_refused_request")])  # fmt: skip
def test_other_refusals_have_our_codes(status: int, code: str) -> None:
    with pytest.raises(StripeError, match=code):
        client({"error": {"type": "invalid_request_error"}}, status).get("/v1/prices/p")


def test_an_answer_from_the_other_mode_is_refused() -> None:
    with pytest.raises(StripeError, match="stripe_mode_mismatch"):
        client({"id": "x", "livemode": True}).get("/v1/prices/p")


def test_an_unreachable_stripe_is_reported() -> None:
    def fail(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("down")

    stripe = StripeClient(settings("sk_test_abc"), transport=httpx2.MockTransport(fail))
    with pytest.raises(StripeError, match="stripe_unreachable"):
        stripe.get("/v1/prices/p")


def test_the_body_is_signed_as_received() -> None:
    # Re-serialising would change the bytes and break the signature.
    assert json.dumps(json.loads(BODY)).encode() != BODY
