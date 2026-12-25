"""Which Terms and Privacy Policy an account accepted (FR-10.1, D-113).

The sign-up form sends the version with the sign-up, and the database stores it (migration
20261227100000). People who came in with Google or GitHub never saw that form, so they accept in
setup, before their first website is read.
"""

from typing import Any
from uuid import UUID

import psycopg

# The date on the public pages. Change it together with apps/web/lib/terms.ts (a test compares
# them) when the text of the Terms or the Privacy Policy changes.
TERMS_VERSION = "2026-12-25"

Connection = psycopg.Connection[Any]


def accepted(connection: Connection, user: UUID) -> bool:
    row = connection.execute(
        "select exists (select from terms_acceptances where user_id = %s)", (user,)
    ).fetchone()
    return bool(row and row[0])


def accept(connection: Connection, user: UUID) -> None:
    """With the server's rights: a customer cannot write or change the record."""
    connection.execute(
        "insert into terms_acceptances (user_id, terms_version) values (%s, %s) "
        "on conflict do nothing",
        (user, TERMS_VERSION),
    )
