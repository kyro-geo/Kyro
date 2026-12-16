from typing import Any

import psycopg
import pytest
from kyro_api.db import ACT_AS_USER
from psycopg import errors
from seed import Account, insert, seed_account

Connection = psycopg.Connection[Any]


@pytest.mark.parametrize("role", ["service_role", "postgres"])
@pytest.mark.parametrize(
    "statement",
    ["update audit_log set action = 'x'", "delete from audit_log", "truncate audit_log"],
)
def test_the_audit_log_only_grows(connection: Connection, role: str, statement: str) -> None:
    connection.execute(f"set local role {role}")
    connection.execute("insert into audit_log (action, target_type) values ('refund', 'user')")
    with pytest.raises((errors.InsufficientPrivilege, errors.RestrictViolation)):
        connection.execute(statement)


def test_a_customer_cannot_write_as_the_team(connection: Connection, account: Account) -> None:
    message = (
        "insert into ticket_messages (user_id, ticket_id, author, body) "
        "select user_id, id, %s, 'text' from support_tickets"
    )
    connection.execute(ACT_AS_USER, {"user_id": str(account.user_id)})
    connection.execute(message, ("user",))
    with pytest.raises(errors.InsufficientPrivilege):
        connection.execute(message, ("team",))


def test_a_ticket_cannot_name_another_accounts_brand(
    connection: Connection, account: Account
) -> None:
    other = seed_account(connection, "b")
    connection.execute(ACT_AS_USER, {"user_id": str(account.user_id)})
    with pytest.raises(errors.InsufficientPrivilege):
        connection.execute(
            "insert into support_tickets (user_id, brand_id, question) values (%s, %s, 'x')",
            (account.user_id, other.brand_id),
        )


def test_a_trial_is_claimed_once(connection: Connection) -> None:
    insert(connection, "one_time_claims", kind="trial_email", value_hash="h")
    insert(connection, "one_time_claims", kind="trial_domain", value_hash="h")
    with pytest.raises(errors.UniqueViolation):
        insert(connection, "one_time_claims", kind="trial_email", value_hash="h")


def test_an_email_is_logged_once(connection: Connection, account: Account) -> None:
    email = {"user_id": account.user_id, "kind": "weekly", "idempotency_key": "weekly:2026-12-14"}
    insert(connection, "email_log", **email)
    with pytest.raises(errors.UniqueViolation), connection.transaction():
        insert(connection, "email_log", **email)
    other = seed_account(connection, "b")
    insert(connection, "email_log", **{**email, "user_id": other.user_id})
