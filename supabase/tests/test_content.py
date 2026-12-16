from typing import Any

import psycopg
import pytest
from kyro_api.db import ACT_AS_USER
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


@pytest.mark.parametrize(
    "statement",
    [
        # D-014: not even by changing the verdict first.
        "update edits set verdict = 'accepted', decision = 'accepted', decided_at = now()",
        "update edits set proposed = 'We are the No. 1 shop'",
        # BR-34: only a measurement verifies.
        "update tasks set status = 'verified'",
        "insert into tasks (brand_id, module, source, title, priority, status, dedupe_key) "
        "select brand_id, module, source, title, 'low', 'verified', 'x' from tasks",
        "insert into task_events (brand_id, task_id, to_status, actor) "
        "select brand_id, id, 'verified', 'system' from tasks",
        # BR-35: the server sets the priority and its reasons.
        "update tasks set priority = 'high'",
        # BR-25: a fact from a page is what Kyro read there.
        "update evidence_items set text = 'We are the No. 1 shop'",
        "insert into evidence_items (brand_id, source, text, url) "
        "select brand_id, 'crawled', 'No. 1', url from evidence_items",
        "update change_sets set detected_live_at = now()",
    ],
)
def test_a_customer_request_cannot_write_what_the_system_records(
    connection: Connection, account: Account, statement: str
) -> None:
    connection.execute(ACT_AS_USER, {"user_id": str(account.user_id)})
    with pytest.raises(errors.InsufficientPrivilege):
        connection.execute(statement)


def test_a_verified_task_can_be_dismissed_or_reopened(
    connection: Connection, account: Account
) -> None:
    connection.execute("update tasks set status = 'verified'")
    connection.execute(ACT_AS_USER, {"user_id": str(account.user_id)})
    connection.execute("update tasks set dismissed_at = now()")
    connection.execute("update tasks set status = 'open', dismissed_at = null")


def test_what_a_customer_decides(connection: Connection, account: Account) -> None:
    connection.execute(ACT_AS_USER, {"user_id": str(account.user_id)})
    for statement in (
        "update edits set decision = 'rejected', decided_at = now()",
        "update tasks set status = 'done'",
        "insert into task_events (brand_id, task_id, from_status, to_status, actor) "
        "select brand_id, id, 'open', 'done', 'user' from tasks",
        "update evidence_items set deleted_at = now()",
        "insert into evidence_items (brand_id, source, text) "
        "select id, 'user', 'Founded in 1999' from brands",
        "update change_sets set export_kind = 'copy', exported_at = now()",
    ):
        assert connection.execute(statement).rowcount == 1, statement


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
