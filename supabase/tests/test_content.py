from typing import Any

import psycopg
import pytest
from psycopg import errors
from seed import Account

Connection = psycopg.Connection[Any]


def refused(connection: Connection, statement: str) -> None:
    with pytest.raises(errors.CheckViolation), connection.transaction():
        connection.execute(statement)


def test_a_high_priority_needs_evidence(connection: Connection, account: Account) -> None:
    """BR-35."""
    refused(connection, "update tasks set why = '[]'")
    refused(connection, """update tasks set why = '"text"'""")
    connection.execute("update tasks set why = '[]', priority = 'medium'")


def test_a_user_cannot_mark_a_task_as_verified(connection: Connection, account: Account) -> None:
    """BR-34: only a later measurement can."""
    refused(connection, "update task_events set to_status = 'verified', actor = 'user'")
    connection.execute("update task_events set to_status = 'verified'")


def test_facts_from_pages_keep_their_address(connection: Connection, account: Account) -> None:
    """BR-25, also after the passage is gone."""
    refused(connection, "update evidence_items set url = null")
    connection.execute("delete from passages")
    assert connection.execute("select passage_id, url from evidence_items").fetchall() == [
        (None, "https://shop.example/")
    ]


def test_a_rejected_edit_cannot_be_accepted(connection: Connection, account: Account) -> None:
    """D-014."""
    refused(connection, "update edits set verdict = 'flagged'")  # Without a reason.
    connection.execute("update edits set verdict = 'rejected', reason = 'drops a key point'")
    refused(connection, "update edits set decision = 'accepted', decided_at = now()")
    connection.execute("update edits set decision = 'rejected', decided_at = now()")


def test_deleting_a_competitor_keeps_the_brand(connection: Connection, account: Account) -> None:
    connection.execute("delete from competitors")
    assert connection.execute("select count(*) from pages").fetchone() == (1,)
    assert connection.execute("select competitor_id from mentions").fetchall() == [(None,)]


def test_deleting_a_brand_keeps_the_ledger(connection: Connection, account: Account) -> None:
    connection.execute("delete from brands")
    assert connection.execute("select brand_id, state from credit_reservations").fetchall() == [
        (None, "reserved")
    ]
    assert connection.execute("select brand_id from support_tickets").fetchall() == [(None,)]
