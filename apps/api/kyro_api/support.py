"""Support tickets: a question to the Kyro team, its answers and its status (FR-8.7, BR-33, D-119).

A ticket is opened by the customer ("Talk to a human") or by the assistant when it cannot answer
from the measured data. The team answers in the admin console. A ticket's text is data: it is shown
as plain text and never goes into an email, a log or an alert (SEC-9).
"""

from datetime import datetime
from typing import Annotated, Any, Literal
from uuid import UUID

import psycopg
from fastapi import APIRouter, Path
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field, field_validator

from kyro_api import mail
from kyro_api.auth import CurrentUser
from kyro_api.brands import Input
from kyro_api.db import Database, user_transaction
from kyro_api.errors import problem, responses
from kyro_api.text import is_plain

router = APIRouter(prefix="/api/support", tags=["support"])
Connection = psycopg.Connection[Any]

# The SRS names no limits. These stop a loop, not a customer with a problem (Q-030).
MOST_TICKETS_DAY = 5
MOST_MESSAGES_DAY = 20

Status = Literal["open", "answered", "closed"]
Body = Annotated[str, Field(min_length=3, max_length=2000)]


class TicketMessage(BaseModel):
    author: Literal["user", "team"]
    body: str
    created_at: datetime


class SupportTicket(BaseModel):
    id: UUID
    question: str
    status: Status
    created_at: datetime
    messages: list[TicketMessage]


MESSAGES = (
    "coalesce((select jsonb_agg(jsonb_build_object('author', m.author, 'body', m.body, "
    "'created_at', m.created_at) order by m.created_at, m.id) from ticket_messages m "
    "where m.ticket_id = t.id), '[]') as messages"
)


class TooManyTicketsError(Exception):
    """The account opened as many tickets today as Kyro takes."""


def open_ticket(
    connection: Connection,
    user: UUID,
    question: str,
    *,
    brand_id: UUID | None = None,
    context: list[dict[str, str]] | None = None,
) -> UUID:
    """Opens a ticket and tells the team by email. The same question while its ticket is still open
    is the same ticket, so a second click or a retry opens nothing new. Uses the server's rights:
    the caller has checked that the brand is the user's own."""
    with connection.transaction():
        connection.execute("select private.lock_account(%s)", (user,))
        row = connection.execute(
            "select id from support_tickets where user_id = %s and question = %s "
            "and status = 'open' order by created_at limit 1",
            (user, question),
        ).fetchone()
        if row is not None:
            return UUID(str(row[0]))
        today = connection.execute(
            "select count(*) from support_tickets where user_id = %s "
            "and created_at > now() - interval '1 day'",
            (user,),
        ).fetchone()
        if today and today[0] >= MOST_TICKETS_DAY:
            raise TooManyTicketsError
        row = connection.execute(
            "insert into support_tickets (user_id, brand_id, question, assistant_context) "
            "values (%s, %s, %s, %s) returning id",
            (user, brand_id, question, Jsonb(context or [])),
        ).fetchone()
        assert row is not None  # noqa: S101 - an insert returns its row
        _tell_team(connection, row[0], "opened")
    return UUID(str(row[0]))


def _tell_team(connection: Connection, ticket: UUID, event: str) -> None:
    """One email for each person in the admin console (FT-32). It names no customer and no text."""
    for (admin,) in connection.execute("select user_id from admin_roles").fetchall():
        mail.queue(connection, admin, "support_team", f"{ticket}:{event}")


def tickets_of(connection: Connection, user: UUID) -> list[SupportTicket]:
    """The latest twenty, newest first."""
    with user_transaction(connection, user), connection.cursor(row_factory=dict_row) as cursor:
        rows = cursor.execute(
            f"select t.id, t.question, t.status, t.created_at, {MESSAGES} "  # noqa: S608
            "from support_tickets t order by t.created_at desc, t.id limit 20"
        ).fetchall()
    return [SupportTicket.model_validate(row) for row in rows]


def one_ticket(connection: Connection, user: UUID, ticket: UUID) -> SupportTicket:
    found = next((t for t in tickets_of(connection, user) if t.id == ticket), None)
    if found is None:
        raise problem(404, "ticket_not_found", "We can't find this question.")
    return found


class Lines(Input):
    """Text that may hold line breaks and tabs, and no other control characters."""

    @field_validator("*")
    @classmethod
    def storable(cls, value: Any) -> Any:
        if not isinstance(value, str):
            return value
        value = value.replace("\r\n", "\n")
        if not is_plain(value, lines=True):
            raise ValueError("Use plain text.")
        return value


class NewTicket(Lines):
    question: Body
    brand_id: UUID | None = None


class NewMessage(Lines):
    body: Body


@router.get("/tickets", operation_id="listTickets", responses=responses(401))
def list_tickets(user: CurrentUser, connection: Database) -> list[SupportTicket]:
    return tickets_of(connection, user)


@router.post(
    "/tickets", status_code=201, operation_id="openTicket", responses=responses(400, 401, 404, 429)
)
def create_ticket(body: NewTicket, user: CurrentUser, connection: Database) -> SupportTicket:
    if body.brand_id is not None:
        with user_transaction(connection, user):
            own = connection.execute(
                "select 1 from brands where id = %s", (body.brand_id,)
            ).fetchone()
        if own is None:
            raise problem(404, "brand_not_found", "We can't find this business.")
    try:
        ticket = open_ticket(connection, user, body.question, brand_id=body.brand_id)
    except TooManyTicketsError:
        raise problem(
            429, "too_many_tickets",
            f"You asked the team {MOST_TICKETS_DAY} questions in one day. Add to one of them, "
            "or ask again tomorrow.",
        ) from None  # fmt: skip
    return one_ticket(connection, user, ticket)


@router.post(
    "/tickets/{ticket_id}/messages",
    status_code=201,
    operation_id="addToTicket",
    responses=responses(400, 401, 404, 409, 429),
)
def add_message(
    ticket_id: Annotated[UUID, Path()], body: NewMessage, user: CurrentUser, connection: Database
) -> SupportTicket:
    """The customer adds to a ticket. An answered one is open again, so the team sees it."""
    with connection.transaction():
        connection.execute("select private.lock_account(%s)", (user,))
        row = connection.execute(
            "select status from support_tickets where id = %s and user_id = %s for update",
            (ticket_id, user),
        ).fetchone()
        if row is None:
            raise problem(404, "ticket_not_found", "We can't find this question.")
        if row[0] == "closed":
            raise problem(409, "ticket_closed", "This question is closed. Ask a new one.")
        sent = connection.execute(
            "select count(*) from ticket_messages where user_id = %s and author = 'user' "
            "and created_at > now() - interval '1 day'",
            (user,),
        ).fetchone()
        if sent and sent[0] >= MOST_MESSAGES_DAY:
            raise problem(429, "too_many_messages", "That is enough for one day. Try tomorrow.")
        message = connection.execute(
            "insert into ticket_messages (user_id, ticket_id, author, body) "
            "values (%s, %s, 'user', %s) returning id",
            (user, ticket_id, body.body),
        ).fetchone()
        assert message is not None  # noqa: S101 - an insert returns its row
        if row[0] == "answered":
            connection.execute(
                "update support_tickets set status = 'open' where id = %s", (ticket_id,)
            )
            _tell_team(connection, ticket_id, str(message[0]))
    return one_ticket(connection, user, ticket_id)
