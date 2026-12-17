"""Structured JSON logs with a correlation ID and without personal data."""

import logging
import re
import sys
import uuid
from typing import Any

import structlog
from structlog.typing import EventDict, WrappedLogger

CORRELATION_KEY = "correlation_id"

# Matches whole words at the end of a key, so "input_tokens" (a count) stays readable.
_SENSITIVE_KEY = re.compile(
    r"(^|[_-])(authorization|cookie|password|passwd|secret|token|api[_-]?key|private[_-]?key"
    r"|service[_-]?key|email|phone|database[_-]?url|redis[_-]?url)$",
    re.IGNORECASE,
)
_SAFE_CORRELATION_ID = re.compile(r"[A-Za-z0-9-]{8,64}")


def _redact(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: "[redacted]" if _SENSITIVE_KEY.search(str(key)) else _redact(item)
            for key, item in value.items()
        }
    if isinstance(value, list | tuple):
        return [_redact(item) for item in value]
    return value


def redact_sensitive(_: WrappedLogger, __: str, event: EventDict) -> EventDict:
    redacted: EventDict = _redact(event)
    return redacted


def hide_database_rows(_: WrappedLogger, __: str, event: EventDict) -> EventDict:
    """Postgres repeats the customer's row in its error details, and a row can have many lines.
    So everything after the mark goes. Celery puts the error in the message itself."""
    for key in ("event", "exception", "error"):
        if isinstance(text := event.get(key), str):
            event[key] = _ROW_DETAIL.sub("DETAIL: [redacted]", text)
    return event


_ROW_DETAIL = re.compile(r"DETAIL: .*", re.DOTALL)


def configure_logging(level: str) -> None:
    """Send every log line, including those of libraries, to stdout as one JSON object."""
    shared: list[structlog.typing.Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
    ]
    structlog.configure(
        processors=[*shared, structlog.stdlib.ProcessorFormatter.wrap_for_formatter],
        wrapper_class=structlog.stdlib.BoundLogger,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=False,
    )
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(
        structlog.stdlib.ProcessorFormatter(
            foreign_pre_chain=shared,
            processors=[
                structlog.stdlib.ProcessorFormatter.remove_processors_meta,
                structlog.processors.format_exc_info,
                hide_database_rows,
                redact_sensitive,
                structlog.processors.JSONRenderer(),
            ],
        )
    )
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)
    for name in ("uvicorn", "uvicorn.error"):
        logging.getLogger(name).handlers = []
        logging.getLogger(name).propagate = True
    # Uvicorn's access log prints query strings. The correlation middleware logs requests instead.
    logging.getLogger("uvicorn.access").disabled = True


def bind_correlation_id(candidate: str | None) -> str:
    """Start a new log context. An ID from outside is used only if it is short and harmless."""
    valid = candidate is not None and _SAFE_CORRELATION_ID.fullmatch(candidate)
    correlation_id = candidate if candidate and valid else str(uuid.uuid4())
    structlog.contextvars.clear_contextvars()
    structlog.contextvars.bind_contextvars(**{CORRELATION_KEY: correlation_id})
    return correlation_id


def current_correlation_id() -> str | None:
    value = structlog.contextvars.get_contextvars().get(CORRELATION_KEY)
    return value if isinstance(value, str) else None
