"""Each payment webhook is applied exactly once, however often it is delivered (FR-10.5, D-074).

The event is stored in `webhook_events`, keyed by provider and event ID, and locked. If it was
already processed or ignored, nothing happens: a replay or a second delivery answers 200 and
changes nothing. Otherwise the handler runs in the same transaction, and the row is marked
processed with it, so a crash between the two cannot happen. If the handler fails, its changes are
rolled back, the row is marked failed, and the provider's next delivery tries again.

Two deliveries at the same moment queue on the row lock; the second sees the first's result.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

import psycopg
import structlog
from psycopg.types.json import Jsonb

log = structlog.stdlib.get_logger(__name__)

Connection = psycopg.Connection[Any]
Outcome = Literal["processed", "ignored", "duplicate"]


@dataclass(frozen=True)
class Incoming:
    provider: Literal["stripe", "safepay"]
    event_id: str
    type: str
    livemode: bool
    payload: dict[str, Any]


class HandlerFailedError(Exception):
    """The handler raised. The event is stored as failed and the provider should retry."""


# A handler applies the event inside the given transaction and returns False when the event does
# not concern Kyro (an unknown type, a customer Kyro does not know): the row is then "ignored".
Handler = Callable[[Connection, Incoming], bool]


def receive(connection: Connection, event: Incoming, handler: Handler) -> Outcome:
    if not connection.autocommit:
        raise RuntimeError("webhooks need an autocommit connection")
    with connection.transaction():
        connection.execute(
            "insert into webhook_events (provider, event_id, type, livemode, payload) "
            "values (%s, %s, %s, %s, %s) on conflict (provider, event_id) do nothing",
            (event.provider, event.event_id, event.type, event.livemode, Jsonb(event.payload)),
        )
        row = connection.execute(
            "select status, type, livemode from webhook_events "
            "where provider = %s and event_id = %s for update",
            (event.provider, event.event_id),
        ).fetchone()
        assert row is not None  # noqa: S101 - inserted or already there, and never deleted
        status, known_type, known_mode = row
        if status in ("processed", "ignored"):
            log.info("webhook_duplicate", provider=event.provider, type=event.type)
            return "duplicate"
        if (known_type, known_mode) != (event.type, event.livemode):
            # The same ID with other content is not a retry: never apply it.
            log.error("webhook_id_reused", provider=event.provider)
            raise HandlerFailedError("event id reused")
        error: str | None = None
        applied = False
        try:
            with connection.transaction():  # A savepoint: a failure undoes only the handler.
                applied = handler(connection, event)
        except Exception as caught:  # Every failure is stored, then raised again.
            # The class name only: a message could hold customer data.
            error = type(caught).__name__
        if error is None:
            outcome: Outcome = "processed" if applied else "ignored"
            connection.execute(
                "update webhook_events set status = %s, attempts = attempts + 1, error = null, "
                "processed_at = now(), payload = null where provider = %s and event_id = %s",
                (outcome, event.provider, event.event_id),
            )
        else:
            connection.execute(
                "update webhook_events set status = 'failed', attempts = attempts + 1, "
                "error = %s where provider = %s and event_id = %s",
                (error, event.provider, event.event_id),
            )
    if error is not None:
        log.error("webhook_failed", provider=event.provider, type=event.type, error=error)
        raise HandlerFailedError(error)
    log.info("webhook_processed", provider=event.provider, type=event.type, outcome=outcome)
    return outcome
