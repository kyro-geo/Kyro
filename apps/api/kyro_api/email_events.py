"""Resend delivery events: bounces and spam complaints (Section 8, D-083).

Resend signs its webhooks the Svix way: the signed content is `<svix-id>.<svix-timestamp>.<raw
body>`, signed with HMAC-SHA256 under the base64 part of the `whsec_` secret. The header
`svix-signature` holds one or more space-separated `v1,<base64 signature>`; any match is enough.
A request older or newer than 5 minutes is refused, so a captured one cannot be replayed later.

Each event is applied once (billing.events, keyed by svix-id, which Resend keeps on retries). Only
a permanent bounce or a complaint marks the address undeliverable, which stops every non-billing
email until the address changes. The stored payload holds the message ID and the bounce type
only: never the address or the subject.
"""

import base64
import hashlib
import hmac
import json
import time
from typing import Annotated, Any

import psycopg
import structlog
from fastapi import APIRouter, Depends, Request
from starlette.concurrency import run_in_threadpool

from kyro_api.billing import events
from kyro_api.billing.webhooks import Connect, _answer, _body, _receive, connector
from kyro_api.settings import Settings, get_settings

log = structlog.stdlib.get_logger(__name__)
router = APIRouter(tags=["email"], include_in_schema=False)

TOLERANCE = 300  # Seconds.
MAX_BODY_BYTES = 256 * 1024
HANDLED = ("email.bounced", "email.complained")


class SignatureError(Exception):
    pass


def verify(secret: str, message_id: str | None, timestamp: str | None, signature: str | None,
           body: bytes, *, now: float | None = None) -> None:  # fmt: skip
    try:
        key = base64.b64decode(secret.removeprefix("whsec_"), validate=True)
    except ValueError:
        raise SignatureError("bad_secret") from None
    if not message_id or not timestamp or not signature:
        raise SignatureError("missing_headers")
    try:
        sent = int(timestamp)
    except ValueError:
        raise SignatureError("bad_timestamp") from None
    if abs((time.time() if now is None else now) - sent) > TOLERANCE:
        raise SignatureError("too_old")
    signed = message_id.encode() + b"." + timestamp.encode() + b"." + body
    expected = base64.b64encode(hmac.new(key, signed, hashlib.sha256).digest())
    for part in signature.split(" "):
        version, _, value = part.partition(",")
        if version == "v1" and hmac.compare_digest(value.encode(), expected):
            return
    raise SignatureError("no_match")


def apply(connection: psycopg.Connection[Any], event: events.Incoming) -> bool:
    """Marks the address undeliverable. False (ignored) for any other event or unknown email."""
    kind = event.payload.get("kind")
    if kind is None:
        return False
    row = connection.execute(
        "select e.user_id from email_log e left join notification_preferences n "
        "on n.user_id = e.user_id where e.provider_message_id = %s "
        # Mail sent to an address the account no longer uses says nothing about the new one.
        "and (n.address_changed_at is null or e.sent_at >= n.address_changed_at)",
        (event.payload.get("email_id"),),
    ).fetchone()
    if row is None:
        return False
    if kind == "bounced":
        connection.execute(
            "update email_log set status = 'bounced' where provider_message_id = %s",
            (event.payload["email_id"],),
        )
    connection.execute(
        "insert into notification_preferences (user_id, undeliverable, undeliverable_at) "
        "select id, %s, now() from profiles where id = %s on conflict (user_id) do update "
        "set undeliverable = excluded.undeliverable, undeliverable_at = excluded.undeliverable_at "
        "where notification_preferences.undeliverable is null",
        (kind, row[0]),
    )
    log.info("email_undeliverable", reason=kind)
    return True


def _summary(kind: str, data: dict[str, Any]) -> dict[str, Any]:
    """What is stored: no address, no subject."""
    email_id = data.get("email_id") if isinstance(data.get("email_id"), str) else None
    found = data.get("bounce")
    bounce: dict[str, Any] = found if isinstance(found, dict) else {}
    bounce_type = bounce.get("type") if isinstance(bounce.get("type"), str) else None
    if kind == "email.complained":
        marked: str | None = "complained"
    elif kind == "email.bounced" and bounce_type == "Permanent":
        marked = "bounced"
    else:
        marked = None  # A temporary or undetermined bounce changes nothing.
    return {"email_id": email_id, "bounce_type": bounce_type, "kind": marked}


@router.post("/api/webhooks/resend")
async def resend_webhook(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
    connect: Annotated[Connect, Depends(connector)],
) -> Any:
    secret = settings.resend_webhook_secret.get_secret_value()
    if not secret:
        log.error("webhook_not_configured", provider="resend")
        return _answer(503, "not_configured")  # Resend retries.
    body = await _body(request, MAX_BODY_BYTES)
    if body is None:
        return _answer(400, "invalid")
    message_id = request.headers.get("svix-id")
    try:
        verify(secret, message_id, request.headers.get("svix-timestamp"),
               request.headers.get("svix-signature"), body)  # fmt: skip
        parsed = json.loads(body)
        kind, data = parsed["type"], parsed.get("data") or {}
        if not isinstance(kind, str) or not isinstance(data, dict):
            raise ValueError
    except SignatureError as error:
        if str(error) == "bad_secret":  # Our setting is broken: Resend should keep retrying.
            log.error("webhook_not_configured", provider="resend")
            return _answer(503, "not_configured")
        log.warning("webhook_signature_invalid", provider="resend", reason=str(error))
        return _answer(400, "invalid")
    except (ValueError, KeyError, TypeError):
        log.warning("webhook_not_an_event", provider="resend")
        return _answer(400, "invalid")
    assert message_id is not None  # noqa: S101 - verify() refused a missing one
    payload = _summary(kind, data) if kind in HANDLED else {"kind": None}
    incoming = events.Incoming("resend", message_id, kind, False, payload)
    return await run_in_threadpool(_receive, connect, incoming, apply)
