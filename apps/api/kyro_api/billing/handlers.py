"""What each payment event does to the account. Every handler runs inside the transaction of
billing.events.receive, so its changes and the event's "processed" mark commit together."""

from collections.abc import Callable
from typing import Any

import psycopg

from kyro_api.billing.events import Handler, Incoming
from kyro_api.settings import Settings

Connection = psycopg.Connection[Any]
StripeHandlers = dict[str, Callable[[Connection, Incoming, Settings], bool]]

# Filled by the subscription, invoice and top-up handlers. A type that is not here is stored as
# ignored.
STRIPE: StripeHandlers = {}


def stripe_handler(settings: Settings) -> Handler:
    def handle(connection: Connection, event: Incoming) -> bool:
        apply = STRIPE.get(event.type)
        return apply(connection, event, settings) if apply else False

    return handle
