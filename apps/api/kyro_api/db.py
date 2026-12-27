"""Database access: for a signed-in user, and for jobs.

The database may be far away (D-124), so statements that do not need each other's answers go out
together in one pipeline: one round trip instead of one for each statement.
"""

import time
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from functools import lru_cache
from typing import Annotated, Any, LiteralString
from uuid import UUID

import psycopg
from fastapi import Depends
from psycopg import sql
from psycopg.pq import TransactionStatus
from psycopg.rows import DictRow, dict_row
from psycopg_pool import ConnectionPool

from kyro_api.settings import get_settings

# Until the transaction ends, only rows that belong to the user are visible (D-023).
# auth.uid() reads the first setting in older Supabase versions and either one in newer ones.
# kyro.history_start hides history that the plan does not include (D-139). It is read with the
# server's rights, so it comes before the role.
ACT_AS_USER = """
select set_config('request.jwt.claim.sub', %(user_id)s, true),
       set_config('request.jwt.claims', json_build_object('sub', %(user_id)s::text)::text, true),
       set_config('kyro.history_start', private.history_start(%(user_id)s::uuid)::text, true),
       set_config('role', 'kyro_user', true)
"""


@contextmanager
def user_transaction(connection: psycopg.Connection[Any], user_id: UUID) -> Iterator[None]:
    """Run one transaction with the rights of `user_id`, which must come from a verified token."""
    if connection.info.transaction_status != TransactionStatus.IDLE:
        # In a nested transaction the user's rights would last until the outer one ends.
        raise RuntimeError("user_transaction cannot run inside another transaction")
    try:
        with connection.pipeline():
            connection.execute("begin")
            connection.execute(ACT_AS_USER, {"user_id": str(user_id)})
        yield
    except BaseException:
        _roll_back(connection)
        raise
    connection.commit()


def _roll_back(connection: psycopg.Connection[Any]) -> None:
    """Ends the transaction, and with it the user's rights. A broken connection has none."""
    if not connection.closed and connection.info.transaction_status != TransactionStatus.IDLE:
        connection.rollback()


def read_as_user(
    connection: psycopg.Connection[Any],
    user_id: UUID,
    query: LiteralString | sql.SQL | sql.Composed,
    params: Sequence[Any] | Mapping[str, Any] | None = None,
) -> list[DictRow]:
    """One read-only query with the rights of `user_id`, as in `user_transaction`, in one round
    trip. The database refuses a write here."""
    if connection.info.transaction_status != TransactionStatus.IDLE:
        raise RuntimeError("read_as_user cannot run inside another transaction")
    try:
        with connection.cursor(row_factory=dict_row) as cursor:
            with connection.pipeline():
                connection.execute("begin read only")
                connection.execute(ACT_AS_USER, {"user_id": str(user_id)})
                cursor.execute(query, params)
                connection.execute("commit")
            # After the pipeline: fetching inside it would cost a second round trip.
            return cursor.fetchall()
    except BaseException:
        _roll_back(connection)
        raise


def ask(
    connection: psycopg.Connection[Any],
    query: LiteralString,
    params: Sequence[Any] | Mapping[str, Any] | None = None,
) -> psycopg.Cursor[Any]:
    """One statement of a pipeline outside a transaction. It is never prepared: when an earlier
    statement of the pipeline fails, psycopg would believe that this one is prepared, and only a
    rollback corrects that. The next request on the connection would fail."""
    return connection.execute(query, params, prepare=False)


@contextmanager
def only_one(connection: psycopg.Connection[Any], row_id: UUID) -> Iterator[bool]:
    """False when another worker has this row. The lock ends with the connection, so a
    crashed worker does not keep it."""
    key = (str(row_id),)
    row = connection.execute("select pg_try_advisory_lock(hashtextextended(%s, 0))", key).fetchone()
    locked = bool(row and row[0])
    try:
        yield locked
    finally:
        if locked:
            connection.execute("select pg_advisory_unlock(hashtextextended(%s, 0))", key)


# A connection that answered this recently is not asked again before it is used. After a restart of
# the database, one request for each of those connections can fail; the pool then replaces it.
FRESH_SECONDS = 60


class PooledConnection(psycopg.Connection[Any]):
    answered_at = 0.0


def _opened(connection: PooledConnection) -> None:
    connection.answered_at = time.monotonic()


def _unlock_all(connection: PooledConnection) -> None:
    """Runs after the answer was sent, when a request gives its connection back."""
    connection.execute("select pg_advisory_unlock_all()")
    connection.answered_at = time.monotonic()


def _check(connection: PooledConnection) -> None:
    if time.monotonic() - connection.answered_at > FRESH_SECONDS:
        ConnectionPool.check_connection(connection)


@lru_cache
def _pool() -> ConnectionPool[PooledConnection]:
    """For the API. Opened by the first request, so the process starts without a database."""
    return ConnectionPool(
        get_settings().database_url.get_secret_value(),
        connection_class=PooledConnection,
        # One screen asks for several things at once, and opening a connection takes many trips.
        min_size=5, max_size=10, timeout=5, open=True,
        kwargs={"autocommit": True, "connect_timeout": 5},
        configure=_opened,
        check=_check,
        # A session lock (db.only_one) must never pass to the next request on this connection.
        reset=_unlock_all,
    )  # fmt: skip


def request_connection() -> Iterator[psycopg.Connection[Any]]:
    with _pool().connection() as connection:
        yield connection


Database = Annotated[psycopg.Connection[Any], Depends(request_connection)]
