"""The payment webhooks (API-21, API-46, FR-10.5, D-074).

An unsigned, badly signed or old request is refused with 400 and logged, and changes nothing. A
signed event is stored and applied exactly once (billing.events). A handler failure answers 500, so
the provider delivers the event again.
"""

from typing import Annotated, Any

import structlog
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from kyro_api.billing import events
from kyro_api.billing import stripe as stripe_api
from kyro_api.billing.handlers import stripe_handler
from kyro_api.db import Database
from kyro_api.settings import Settings, get_settings

log = structlog.stdlib.get_logger(__name__)
router = APIRouter(tags=["billing"], include_in_schema=False)


async def _body(request: Request) -> bytes | None:
    """The raw bytes, as signed. None when the body is too large to be an event."""
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > stripe_api.MAX_BODY_BYTES:
            return None
        chunks.append(chunk)
    return b"".join(chunks)


def _answer(status: int, code: str) -> JSONResponse:
    return JSONResponse({"code": code}, status)


@router.post("/api/webhooks/stripe")
async def stripe_webhook(
    request: Request,
    connection: Database,
    settings: Annotated[Settings, Depends(get_settings)],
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
    incoming = events.Incoming("stripe", event.id, event.type, event.livemode, event.object)
    try:
        outcome = events.receive(connection, incoming, stripe_handler(settings))
    except events.HandlerFailedError:
        return _answer(500, "failed")
    return {"received": True, "outcome": outcome}
