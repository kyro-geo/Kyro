"""Cloudflare Turnstile: is a person asking for this free scan? (CLAUDE.md Section 6, D-113)

The browser gets a token from Cloudflare's widget; this server asks Cloudflare whether it is real.
Each token works once and for five minutes.

Without a key, a local server uses Cloudflare's published test key, which accepts every token. A
server that is not local never does. There the check is off unless HUMAN_CHECK_ENABLED is true
(D-133); once on, a missing key refuses the free scan and logs an error.
"""

from collections.abc import Callable
from typing import Annotated

import httpx2
import structlog
from fastapi import Depends

from kyro_api.errors import problem
from kyro_api.settings import Settings, get_settings

log = structlog.stdlib.get_logger(__name__)
VERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"
# https://developers.cloudflare.com/turnstile/troubleshooting/testing/ (read 25 December 2026)
TEST_SECRET = "1x0000000000000000000000000000000AA"  # noqa: S105 - published by Cloudflare
TEST_SECRETS = frozenset(
    {TEST_SECRET, "2x0000000000000000000000000000000AA", "3x0000000000000000000000000000000AA"}
)
MOST_TOKEN = 2048  # Cloudflare's own limit.
TIMEOUT = httpx2.Timeout(8.0, connect=4.0)

HumanCheck = Callable[[str | None], None]


def secret_of(settings: Settings) -> str | None:
    """The key to check with, or None when this server must refuse."""
    key = settings.turnstile_secret_key.get_secret_value().strip()
    if settings.environment == "local":
        return key or TEST_SECRET
    return key if key and key not in TEST_SECRETS else None


def verify(
    token: str | None, settings: Settings, *, transport: httpx2.BaseTransport | None = None
) -> None:
    """Returns when Cloudflare says a person sent the token, or when the check is off."""
    if settings.environment != "local" and not settings.human_check_enabled:
        return
    secret = secret_of(settings)
    if secret is None:
        log.error("turnstile_not_configured")
        raise problem(
            503, "human_check_unavailable", "New free scans are not open right now. Try again soon."
        )
    failed = problem(
        400, "human_check_failed", "We could not check that you are a person. Please try again."
    )
    if not token or len(token) > MOST_TOKEN:
        raise failed
    try:
        with httpx2.Client(timeout=TIMEOUT, transport=transport) as client:
            answer = client.post(VERIFY_URL, data={"secret": secret, "response": token})
        body = answer.json()
        success = isinstance(body, dict) and body.get("success") is True
        codes = body.get("error-codes") if isinstance(body, dict) else None
    except (httpx2.HTTPError, ValueError):
        log.warning("turnstile_unreachable")
        raise problem(
            503, "human_check_unavailable", "The check is not answering. Try again in a minute."
        ) from None
    if success:
        return
    # Error codes name the reason ("timeout-or-duplicate"), never the person or the token.
    log.warning("turnstile_refused", codes=codes if isinstance(codes, list) else None)
    raise failed


def get_human_check(settings: Annotated[Settings, Depends(get_settings)]) -> HumanCheck:
    return lambda token: verify(token, settings)


HumanCheckDep = Annotated[HumanCheck, Depends(get_human_check)]
