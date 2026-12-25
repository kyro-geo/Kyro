"""The two ways to read and write as a customer (D-023, D-124): the same rights as before, with
fewer round trips. Whatever happens inside, the customer's rights end with the transaction."""

import psycopg
import pytest
from conftest import Connection
from kyro_api.db import read_as_user, user_transaction
from psycopg.pq import TransactionStatus
from seed import Account, seed_account

WHO = "select current_user::text as role, auth.uid() as uid"


@pytest.fixture
def people(db: Connection) -> tuple[Account, Account]:
    return seed_account(db, "db-one"), seed_account(db, "db-two")


def _as_server(db: Connection) -> None:
    assert db.info.transaction_status == TransactionStatus.IDLE
    row = db.execute(WHO).fetchone()
    assert row == ("postgres", None)


def test_a_read_sees_only_the_customers_rows(
    db: Connection, people: tuple[Account, Account]
) -> None:
    one, two = people
    assert read_as_user(db, one.user_id, WHO) == [{"role": "kyro_user", "uid": one.user_id}]
    _as_server(db)
    for person in (one, two):
        rows = read_as_user(db, person.user_id, "select distinct user_id from brands")
        assert [row["user_id"] for row in rows] == [person.user_id]
    _as_server(db)


def test_a_read_cannot_write(db: Connection, people: tuple[Account, Account]) -> None:
    with pytest.raises(psycopg.errors.ReadOnlySqlTransaction):
        read_as_user(db, people[0].user_id, "update brands set name = 'x' returning id")
    _as_server(db)


def test_a_failed_read_leaves_no_rights_behind(
    db: Connection, people: tuple[Account, Account]
) -> None:
    for broken in ("select nothing_here from brands", "select 1 / 0"):
        with pytest.raises(psycopg.Error):
            read_as_user(db, people[0].user_id, broken)
        _as_server(db)


def test_a_transaction_commits_or_leaves_nothing(
    db: Connection, people: tuple[Account, Account]
) -> None:
    one = people[0].user_id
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


def test_neither_runs_inside_another_transaction(
    db: Connection, people: tuple[Account, Account]
) -> None:
    one = people[0].user_id
    with db.transaction():
        with pytest.raises(RuntimeError):
            read_as_user(db, one, WHO)
        with pytest.raises(RuntimeError), user_transaction(db, one):
            pass
