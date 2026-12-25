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
from fastapi.testclient import TestClient
from kyro_api import brands, jobs
from kyro_api.db import request_connection
from kyro_api.dbguard import RemoteDatabaseError, require_local_database
from kyro_api.human_check import get_human_check
from kyro_api.main import create_app
from kyro_api.settings import Settings, get_settings
from pydantic import SecretStr
from seed import Account, seed_account

MIGRATIONS = sorted((Path(__file__).parent.parent / "migrations").glob("*.sql"))
URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql://postgres:kyro-local-only@127.0.0.1:5433/postgres"
)

Connection = psycopg.Connection[Any]
SECRET = "a-test-secret-with-at-least-64-characters-because-one-test-uses-sha-512"  # noqa: S105
AUTH_URL = "http://auth.test"


@pytest.fixture(scope="session")
def database_url() -> str:
    try:
        require_local_database(URL, purpose="the database tests", opt_in=False)
    except RemoteDatabaseError as error:
        pytest.exit(f"TEST_DATABASE_URL: {error}", returncode=1)
    sources = [Path(__file__).parent / "gotrue_tables.sql", *MIGRATIONS]
    fingerprint = hashlib.sha256(b"".join(file.read_bytes() for file in sources)).hexdigest()
    with psycopg.connect(URL) as connection:
        applied = connection.execute(
            "select obj_description(oid, 'pg_class') from pg_class "
            "where oid = to_regclass('public.profiles')"
        ).fetchone()
        if applied is None:
            # The auth schema belongs to the database's owner, as in Supabase.
            owner = psycopg.conninfo.make_conninfo(URL, user="supabase_admin")
            with psycopg.connect(owner, autocommit=True) as admin:
                admin.execute((Path(__file__).parent / "gotrue_tables.sql").read_bytes())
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


# The API against this database: shared by the tests of its routes. -----------------------


class Jobs:
    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []
        self.down = False

    def __call__(self, job: str, id: str) -> None:
        if self.down:
            raise jobs.QueueUnavailableError
        self.sent.append((job, id))


@pytest.fixture
def db(database_url: str) -> Iterator[Connection]:
    with psycopg.connect(database_url, autocommit=True) as connection:
        # The usual website had its trial, so its accounts are on Free in whatever order tests run.
        connection.execute(
            "insert into one_time_claims (kind, value_hash) values "
            "('trial_domain', encode(sha256('shop.example.com'), 'hex')) on conflict do nothing"
        )
        yield connection
        connection.execute("delete from auth.users where email like '%@example.test'")


@pytest.fixture
def queue() -> Jobs:
    return Jobs()


@pytest.fixture
def settings() -> Settings:
    return Settings(
        _env_file=None,
        supabase_url=AUTH_URL,
        supabase_jwt_secret=SecretStr(SECRET),
        openai_api_key=SecretStr("not-a-real-key"),
        gemini_api_key=SecretStr("not-a-real-key"),
    )


@pytest.fixture
def api(
    database_url: str,
    db: Connection,
    queue: Jobs,
    settings: Settings,
    request: pytest.FixtureRequest,
    monkeypatch: pytest.MonkeyPatch,
) -> TestClient:
    app = create_app()
    if request.node.get_closest_marker("free_scan") is None:
        # Most tests give two accounts the same website, so only ownership tells their rows apart.
        # test_sign_up.py tests the rule of one free scan for each website.
        monkeypatch.setattr(brands, "claim_free_scan", lambda *_: None)

    def connect() -> Iterator[Connection]:
        with psycopg.connect(database_url, autocommit=True) as connection:
            yield connection

    app.dependency_overrides = {
        get_settings: lambda: settings,
        request_connection: connect,
        jobs.get_queue: lambda: queue,
        get_human_check: lambda: lambda _: None,  # No test asks Cloudflare.
    }
    return TestClient(app)
