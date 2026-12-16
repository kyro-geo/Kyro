"""NF-08: two accounts, every table, no row of the other account (BR-13, NFR-8)."""

from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest
from check_access import BACKEND_ONLY, SHARED
from kyro_api.db import ACT_AS_USER, user_transaction
from psycopg import errors, sql
from psycopg.types.json import Jsonb
from seed import Account, seed_account

Connection = psycopg.Connection[Any]


def tables(connection: Connection) -> list[str]:
    rows = connection.execute(
        "select tablename from pg_tables where schemaname = 'public' order by 1"
    )
    return [name for (name,) in rows if name not in BACKEND_ONLY and name not in SHARED]


def rows(connection: Connection, table: str) -> set[str]:
    query = sql.SQL("select t::text from public.{} t").format(sql.Identifier(table))
    return {text for (text,) in connection.execute(query)}


def rows_of(connection: Connection, table: str, account: Account) -> set[str]:
    act_as(connection, account.user_id)
    found = rows(connection, table)
    stop_acting(connection)
    return found


def act_as(connection: Connection, user_id: UUID) -> None:
    connection.execute(ACT_AS_USER, {"user_id": str(user_id)})


def stop_acting(connection: Connection) -> None:
    connection.execute("reset role")


def may(connection: Connection, table: str, privilege: str, column: str | None = None) -> bool:
    """Without a column, also true when only some columns are granted."""
    if column:
        call = "has_column_privilege('kyro_user', format('public.%%I', %s::text), %s::text, %s)"
        values = [table, column, privilege]
    else:
        kind = "table" if privilege == "delete" else "any_column"
        call = f"has_{kind}_privilege('kyro_user', format('public.%%I', %s::text), %s)"
        values = [table, privilege]
    row = connection.execute(f"select {call}", values).fetchone()
    return row is not None and row[0]


def test_each_account_sees_exactly_its_own_rows(connection: Connection) -> None:
    names = tables(connection)
    before = {name: rows(connection, name) for name in names}
    first = seed_account(connection, "a")
    own = {name: rows(connection, name) - before[name] for name in names}
    second = seed_account(connection, "b")
    other = {name: rows(connection, name) - before[name] - own[name] for name in names}
    assert [name for name in names if not own[name] or not other[name]] == [], "seed these tables"

    for account, expected in ((first, own), (second, other)):
        act_as(connection, account.user_id)
        assert {name: rows(connection, name) for name in names} == expected
        stop_acting(connection)

    act_as(connection, uuid4())
    assert {name: rows(connection, name) for name in names} == {name: set() for name in names}


def test_no_write_reaches_the_other_account(connection: Connection, account: Account) -> None:
    other = seed_account(connection, "b")
    names = tables(connection)
    columns = {
        name: [
            column
            for (column,) in connection.execute(
                "select column_name from information_schema.columns "
                "where table_schema = 'public' and table_name = %s order by ordinal_position",
                (name,),
            )
        ]
        for name in names
    }
    theirs = {name: rows_of(connection, name, other) for name in names}

    insertable = {
        name: [column for column in columns[name] if may(connection, name, "insert", column)]
        for name in names
    }
    updatable = {
        name: [column for column in columns[name] if may(connection, name, "update", column)]
        for name in names
    }
    tried = 0
    for name in names:
        table = sql.Identifier(name)
        if may(connection, name, "update"):
            first_column = sql.Identifier(updatable[name][0])
            tried += 1
            act_as(connection, account.user_id)
            connection.execute(
                sql.SQL("update public.{} set {c} = {c}").format(table, c=first_column)
            )
            stop_acting(connection)
        for column, own, value in (
            ("brand_id", account.brand_id, other.brand_id),
            ("user_id", account.user_id, other.user_id),
        ):
            if column not in columns[name]:
                continue
            if column in updatable[name]:
                # Reads no column, so only the update policy protects the other account's rows.
                take = sql.SQL("update public.{} set {} = %s").format(table, sql.Identifier(column))
                count = len(rows_of(connection, name, account))
                act_as(connection, account.user_id)
                with connection.transaction():
                    assert connection.execute(take, (own,)).rowcount == count, name
                stop_acting(connection)
            # A copy of the account's own row, moved to the other account.
            if may(connection, name, "insert"):
                tried += 1
                row = sql.SQL(
                    "insert into public.{t} ({c}) select {c} from "
                    "(select (jsonb_populate_record(t, %s::jsonb)).* from public.{t} t limit 1) r"
                ).format(t=table, c=sql.SQL(", ").join(map(sql.Identifier, insertable[name])))
                # Values that a customer may write, so that only the owner is wrong.
                allowed = {"id": str(uuid4()), "actor": "user", "source": "user", "author": "user"}
                changes = {key: allowed[key] for key in allowed if key in insertable[name]}
                act_as(connection, account.user_id)
                try:
                    with connection.transaction(force_rollback=True):
                        connection.execute(row, (Jsonb(changes),))
                except (errors.UniqueViolation, errors.CheckViolation):
                    pass  # The policy let it through; a copy breaks another rule.
                with pytest.raises(errors.InsufficientPrivilege), connection.transaction():
                    connection.execute(row, (Jsonb({**changes, column: str(value)}),))
                stop_acting(connection)
            if may(connection, name, "update"):
                tried += 1
                move = sql.SQL("update public.{} set {} = %s").format(table, sql.Identifier(column))
                act_as(connection, account.user_id)
                with pytest.raises(errors.InsufficientPrivilege), connection.transaction():
                    connection.execute(move, (value,))
                stop_acting(connection)
        if may(connection, name, "delete"):
            tried += 1
            act_as(connection, account.user_id)
            connection.execute(sql.SQL("delete from public.{}").format(table))
            stop_acting(connection)
    assert tried > 0

    assert {name: rows_of(connection, name, other) for name in names} == theirs


def test_the_database_refuses_rows_that_mix_two_brands(
    connection: Connection, account: Account
) -> None:
    """Even trusted code cannot attach one customer's row to another customer's parent."""
    other = seed_account(connection, "b")
    links = connection.execute(
        """
        select c.conrelid::regclass::text, array_agg(a.attname::text)
        from pg_constraint c
        join pg_attribute a on a.attrelid = c.conrelid and a.attnum = any (c.conkey)
        where c.contype = 'f' and c.connamespace = 'public'::regnamespace
          and exists (select from pg_attribute b where b.attrelid = c.confrelid
                      and b.attname = 'brand_id' and b.attnotnull)
        group by c.oid, c.conrelid
        """
    ).fetchall()
    assert links
    unscoped = [(table, columns) for table, columns in links if "brand_id" not in columns]
    assert unscoped == [], "use (brand_id, parent_id) in these foreign keys"

    page = connection.execute(
        "select id from pages where brand_id = %s", (account.brand_id,)
    ).fetchone()
    assert page is not None
    with pytest.raises(errors.ForeignKeyViolation), connection.transaction():
        connection.execute(
            "insert into passages (brand_id, page_id, stable_id, text, content_hash) "
            "values (%s, %s, 'x', 'x', 'x')",
            (other.brand_id, page[0]),
        )


@pytest.mark.parametrize("role", ["anon", "authenticated"])
def test_the_public_data_api_reaches_nothing(
    connection: Connection, account: Account, role: str
) -> None:
    names = [*tables(connection), *BACKEND_ONLY, *SHARED]
    connection.execute(
        "select set_config('request.jwt.claim.sub', %s::text, true)", (account.user_id,)
    )
    connection.execute(sql.SQL("set local role {}").format(sql.Identifier(role)))
    for name in names:
        with pytest.raises(errors.InsufficientPrivilege), connection.transaction():
            connection.execute(sql.SQL("select from public.{}").format(sql.Identifier(name)))


def test_user_transaction_ends_with_the_users_rights(database_url: str) -> None:
    with psycopg.connect(database_url, autocommit=True) as connection:
        with user_transaction(connection, uuid4()):
            assert connection.execute("select current_user").fetchone() == ("kyro_user",)
            assert connection.execute("select count(*) from brands").fetchone() == (0,)
        assert connection.execute("select current_user").fetchone() == ("postgres",)
        with (
            connection.transaction(),
            pytest.raises(RuntimeError),
            user_transaction(connection, uuid4()),
        ):
            pass


def test_deleting_the_account_deletes_its_rows(connection: Connection) -> None:
    """BR-17. Only invoices, without the user, and answers that never named one stay."""
    names = [name for name in tables(connection) if name not in ("invoices", "shared_answers")]
    before = {name: rows(connection, name) for name in names}
    account = seed_account(connection, "a")
    connection.execute("delete from auth.users where id = %s", (account.user_id,))
    assert {name: rows(connection, name) for name in names} == before
    assert connection.execute(
        "select user_id from invoices where provider_invoice_id = %s", (f"in_{account.user_id}",)
    ).fetchone() == (None,)
