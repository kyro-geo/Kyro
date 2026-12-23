"""The payment webhooks (API-21, API-46, FR-10.5, D-074).

An unsigned, badly signed or old request is refused with 400 and logged, and changes nothing. A
signed event is stored and applied exactly once (billing.events). A handler failure answers 500, so
the provider delivers the event again.
"""

from collections.abc import Callable, Generator, Iterator
from typing import Annotated, Any, cast

import psycopg
import structlog
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from kyro_api.billing import events, pkr, stripe_handlers  # noqa: F401 - registers the handlers
from kyro_api.billing import safepay as safepay_api
from kyro_api.billing import stripe as stripe_api
from kyro_api.billing.handlers import stripe_handler
from kyro_api.db import request_connection
from kyro_api.settings import Settings, get_settings

log = structlog.stdlib.get_logger(__name__)
router = APIRouter(tags=["billing"], include_in_schema=False)


async def _body(request: Request, limit: int = stripe_api.MAX_BODY_BYTES) -> bytes | None:
    """The raw bytes, as signed. None when the body is too large to be an event."""
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > limit:
            return None
        chunks.append(chunk)
    return b"".join(chunks)


def _answer(status: int, code: str) -> JSONResponse:
    return JSONResponse({"code": code}, status)


Connect = Callable[[], Iterator[psycopg.Connection[Any]]]


def connector() -> Connect:
    """A connection is taken only after the signature is checked, so unsigned requests cannot use
    up the pool."""
    return request_connection


def _receive(connect: Connect, incoming: events.Incoming, handler: events.Handler) -> Any:
    # Blocking database work, run in a thread so the event loop is never held (it may wait for a
    # row lock while another delivery of the same event finishes).
    # request_connection and the tests' stand-ins are generators.
    opened = cast(Generator[psycopg.Connection[Any]], connect())
    try:
        connection = next(opened)
        return {"received": True, "outcome": events.receive(connection, incoming, handler)}
    except events.EventIdReusedError:
        return _answer(400, "id_reused")  # Not a retry: Stripe should stop.
    except events.HandlerFailedError:
        return _answer(500, "failed")  # Stripe delivers it again.
    finally:
        opened.close()  # Returns the connection to the pool.


@router.post("/api/webhooks/stripe")
async def stripe_webhook(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    connect: Annotated[Connect, Depends(connector)],
) -> Any:
    secret = settings.stripe_webhook_secret.get_secret_value()
    if not secret:
        log.error("webhook_not_configured", provider="stripe")
        return _answer(503, "not_configured")  # Stripe retries for days.
    body = await _body(request)
    if body is None:
        log.warning("webhook_too_large", provider="stripe")
        return _answer(400, "invalid")
    try:
        stripe_api.verify_signature(body, request.headers.get("stripe-signature"), secret)
        event = stripe_api.parse_event(body)
    except stripe_api.SignatureError as error:
        log.warning("webhook_signature_invalid", provider="stripe", reason=str(error))
        return _answer(400, "invalid")
    except ValueError:
        log.warning("webhook_not_an_event", provider="stripe")
        return _answer(400, "invalid")
    if event.livemode != settings.billing_live_mode:
        # A live event never reaches test billing, and the reverse (D-074).
        log.error("webhook_mode_mismatch", provider="stripe", livemode=event.livemode)
        return _answer(400, "mode_mismatch")
    incoming = events.Incoming(
        "stripe", event.id, event.type, event.livemode, event.object, event.created
    )
    return await run_in_threadpool(_receive, connect, incoming, stripe_handler(settings))


def get_safepay(settings: Annotated[Settings, Depends(get_settings)]) -> Any:
    """The Safepay client, or None while the adapter is off (D-075)."""
    try:
        return safepay_api.SafepayClient(settings)
    except stripe_api.BillingNotReadyError:
        return None


@router.post("/api/webhooks/safepay")
async def safepay_webhook(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    connect: Annotated[Connect, Depends(connector)],
    client: Annotated[Any, Depends(get_safepay)],
) -> Any:
    """No real Safepay webhook has been seen yet (D-109). Off unless SAFEPAY_ENABLED.
    The body is only a hint: the order is applied from the state that Kyro reads from Safepay
    (billing.pkr.apply)."""
    if client is None:
        return _answer(404, "not_found")
    secret = settings.safepay_webhook_secret.get_secret_value()
    if not secret:
        log.error("webhook_not_configured", provider="safepay")
        return _answer(503, "not_configured")
    body = await _body(request, safepay_api.MAX_BODY_BYTES)
    if body is None:
        log.warning("webhook_too_large", provider="safepay")
        return _answer(400, "invalid")
    try:
        safepay_api.verify_signature(body, request.headers.get("x-sfpy-signature"), secret)
        event = safepay_api.parse_event(body)
    except stripe_api.SignatureError as error:
        log.warning("webhook_signature_invalid", provider="safepay", reason=str(error))
        return _answer(400, "invalid")
    except ValueError:
        log.warning("webhook_not_an_event", provider="safepay")
        return _answer(400, "invalid")
    # Only the tracker is kept: Kyro reads the rest from Safepay.
    incoming = events.Incoming("safepay", event.id, event.type, False, {"tracker": event.tracker})
    return await run_in_threadpool(_receive, connect, incoming, pkr.handler(client))
