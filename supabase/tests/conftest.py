"""A database with every migration applied. Nothing here is mocked.

Start it first:
    docker compose -f infra/docker-compose.yml up --wait --force-recreate db-test
"""

import hashlib
import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import psycopg
import pytest
from seed import Account, seed_account

MIGRATIONS = sorted((Path(__file__).parent.parent / "migrations").glob("*.sql"))
URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql://postgres:kyro-local-only@127.0.0.1:5433/postgres"
)

Connection = psycopg.Connection[Any]


@pytest.fixture(scope="session")
def database_url() -> str:
    if psycopg.conninfo.conninfo_to_dict(URL).get("host") not in ("127.0.0.1", "localhost"):
        pytest.exit("TEST_DATABASE_URL must be a local database", returncode=1)
    fingerprint = hashlib.sha256(b"".join(file.read_bytes() for file in MIGRATIONS)).hexdigest()
    with psycopg.connect(URL) as connection:
        applied = connection.execute(
            "select obj_description(oid, 'pg_class') from pg_class "
            "where oid = to_regclass('public.profiles')"
        ).fetchone()
        if applied is None:
            for file in MIGRATIONS:
                connection.execute(file.read_bytes())
            connection.execute(f"comment on table public.profiles is '{fingerprint}'")
        elif applied[0] != fingerprint:
            pytest.exit(
                "The test database has other migrations. Recreate it: docker compose -f "
                "infra/docker-compose.yml up --wait --force-recreate db-test",
                returncode=1,
            )
    return URL


@pytest.fixture
def connection(database_url: str) -> Iterator[Connection]:
    """One transaction, rolled back after the test."""
    with psycopg.connect(database_url) as connection:
        yield connection
        connection.rollback()


@pytest.fixture
def account(connection: Connection) -> Account:
    return seed_account(connection, "a")
