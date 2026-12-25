"""The two ways to read and write as a customer (D-023, D-124): the same rights as before, with
fewer round trips. Whatever happens inside, the customer's rights end with the transaction."""

from uuid import UUID

import psycopg
import pytest
from conftest import Connection
from kyro_api.db import ask, read_as_user, user_transaction
from psycopg.pq import TransactionStatus
from seed import create_user, insert

WHO = (
    "select current_user::text as role, "
    "current_setting('request.jwt.claims', true)::json ->> 'sub' as uid"
)


@pytest.fixture
def people(db: Connection) -> tuple[UUID, UUID]:
    """Two accounts with one brand each."""
    one, two = create_user(db), create_user(db)
    for user in (one, two):
        insert(db, "brands", user_id=user, domain="db-access.example")
    return one, two


def _as_server(db: Connection) -> None:
    assert db.info.transaction_status == TransactionStatus.IDLE
    assert db.execute("select current_user::text").fetchone() == ("postgres",)


def test_a_read_sees_only_the_customers_rows(db: Connection, people: tuple[UUID, UUID]) -> None:
    one, two = people
    assert read_as_user(db, one, WHO) == [{"role": "kyro_user", "uid": str(one)}]
    _as_server(db)
    for person in (one, two):
        rows = read_as_user(db, person, "select distinct user_id from brands")
        assert [row["user_id"] for row in rows] == [person]
    _as_server(db)


def test_a_read_cannot_write(db: Connection, people: tuple[UUID, UUID]) -> None:
    with pytest.raises(psycopg.errors.ReadOnlySqlTransaction):
        read_as_user(db, people[0], "update brands set name = 'x' returning id")
    _as_server(db)


def test_a_failed_read_leaves_no_rights_behind(db: Connection, people: tuple[UUID, UUID]) -> None:
    for broken in ("select nothing_here from brands", "select 1 / 0"):
        with pytest.raises(psycopg.Error):
            read_as_user(db, people[0], broken)
        _as_server(db)


def test_a_transaction_commits_or_leaves_nothing(db: Connection, people: tuple[UUID, UUID]) -> None:
    one = people[0]
    name = "select display_name from profiles where id = %s"
    with user_transaction(db, one):
        db.execute("update profiles set display_name = 'Kept' where id = %s", (one,))
        with pytest.raises(psycopg.errors.DivisionByZero), db.transaction():
            db.execute("update profiles set display_name = 'Lost' where id = %s", (one,))
            db.execute("select 1 / 0")
    _as_server(db)
    assert db.execute(name, (one,)).fetchone() == ("Kept",)
    with pytest.raises(ValueError, match="stop"), user_transaction(db, one):
        db.execute("update profiles set display_name = 'Lost' where id = %s", (one,))
        raise ValueError("stop")
    _as_server(db)
    assert db.execute(name, (one,)).fetchone() == ("Kept",)


def test_neither_runs_inside_another_transaction(db: Connection, people: tuple[UUID, UUID]) -> None:
    one = people[0]
    with db.transaction():
        with pytest.raises(RuntimeError):
            read_as_user(db, one, WHO)
        with pytest.raises(RuntimeError), user_transaction(db, one):
            pass


def test_a_failed_batch_does_not_break_the_next_request(
    db: Connection, people: tuple[UUID, UUID]
) -> None:
    """psycopg prepares a statement on its sixth use. If an earlier one fails in that batch, the
    connection must still work (D-124)."""
    for turn in range(12):
        try:
            with db.pipeline():
                ask(db, "select 1 / %s", (0 if turn % 2 else 1,))
                answer = ask(db, "select %s::int as n", (turn,))
            assert answer.fetchone() == (turn,)
        except psycopg.errors.DivisionByZero:
            assert turn % 2
    _as_server(db)
