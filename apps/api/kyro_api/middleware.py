"""Gives every request a correlation ID, one log line and a safe error response."""

import time

import structlog
from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from kyro_api.logs import bind_correlation_id

CORRELATION_HEADER = "X-Correlation-ID"

log = structlog.stdlib.get_logger(__name__)


class CorrelationMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        correlation_id = bind_correlation_id(Headers(scope=scope).get(CORRELATION_HEADER))
        started = time.perf_counter()
        status = 0

        async def send_with_id(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)[CORRELATION_HEADER] = correlation_id
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        except Exception:
            log.exception("request_failed")
            if status:  # The response has started, so it can no longer be replaced.
                raise
            error = JSONResponse(
                {"detail": "Something went wrong.", "correlation_id": correlation_id}, 500
            )
            await error(scope, receive, send_with_id)
        finally:
            # The path template, never the query string or the real path: both can hold user data.
            route = getattr(scope.get("route"), "path", None)
            log.info(
                "request",
                method=scope["method"],
                route=route or "unmatched",
                status=status,
                duration_ms=round((time.perf_counter() - started) * 1000, 1),
            )
