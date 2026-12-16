"""Database access on behalf of a signed-in user."""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any
from uuid import UUID

import psycopg
from psycopg.pq import TransactionStatus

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
