"""Database access: for a signed-in user, and for jobs."""

from collections.abc import Iterator
from contextlib import contextmanager
from functools import lru_cache
from typing import Annotated, Any
from uuid import UUID

import psycopg
from fastapi import Depends
from psycopg.pq import TransactionStatus
from psycopg_pool import ConnectionPool

from kyro_api.settings import get_settings

# Until the transaction ends, only rows that belong to the user are visible (D-023).
# auth.uid() reads the first setting in older Supabase versions and either one in newer ones.
ACT_AS_USER = """
select set_config('request.jwt.claim.sub', %(user_id)s, true),
       set_config('request.jwt.claims', json_build_object('sub', %(user_id)s::text)::text, true),
       set_config('role', 'kyro_user', true)
"""


@contextmanager
def user_transaction(connection: psycopg.Connection[Any], user_id: UUID) -> Iterator[None]:
    """Run one transaction with the rights of `user_id`, which must come from a verified token."""
    if connection.info.transaction_status != TransactionStatus.IDLE:
        # In a nested transaction the user's rights would last until the outer one ends.
        raise RuntimeError("user_transaction cannot run inside another transaction")
    with connection.transaction():
        connection.execute(ACT_AS_USER, {"user_id": str(user_id)})
        yield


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


def _unlock_all(connection: psycopg.Connection[Any]) -> None:
    connection.execute("select pg_advisory_unlock_all()")


@lru_cache
def _pool() -> ConnectionPool:
    """For the API. Opened by the first request, so the process starts without a database."""
    return ConnectionPool(
        get_settings().database_url.get_secret_value(),
        min_size=1, max_size=10, timeout=5, open=True,
        kwargs={"autocommit": True, "connect_timeout": 5},
        check=ConnectionPool.check_connection,
        # A session lock (db.only_one) must never pass to the next request on this connection.
        reset=_unlock_all,
    )  # fmt: skip


def request_connection() -> Iterator[psycopg.Connection[Any]]:
    with _pool().connection() as connection:
        yield connection


Database = Annotated[psycopg.Connection[Any], Depends(request_connection)]
