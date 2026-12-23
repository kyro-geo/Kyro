"""`scripts/check_access.py` as a command: read-only, and only on a database it may reach.

These run against the local test database (db-test) only; nothing here reaches staging.
"""

from collections.abc import Iterator
from typing import Any

import check_access
import psycopg
import pytest
from kyro_api.dbguard import OPT_IN
from kyro_api.settings import get_settings
from migrate import MIGRATIONS

Connection = psycopg.Connection[Any]
HOSTED = "postgresql://postgres.abcd:secret@aws-0-eu-central-1.pooler.supabase.com:6543/postgres"
VERSIONS = sorted(file.name[:14] for file in MIGRATIONS.glob("*.sql"))
HISTORY = (
    "create schema if not exists supabase_migrations;"
    "create table if not exists supabase_migrations.schema_migrations "
    "(version text primary key, statements text[], name text);"
)


@pytest.fixture
def local(database_url: str, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setenv("ENVIRONMENT", "local")
    monkeypatch.delenv(OPT_IN, raising=False)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def _history(connection: Connection, versions: list[str]) -> None:
    connection.execute(HISTORY)
    for version in versions:
        connection.execute(
            "insert into supabase_migrations.schema_migrations (version) values (%s)", (version,)
        )


def test_the_command_checks_the_local_database(
    local: None, capsys: pytest.CaptureFixture[str]
) -> None:
    # The test database is built without scripts/migrate.py, so it has no migration history.
    assert check_access.main([]) == 1
    out = capsys.readouterr().out
    assert f"0 of {len(VERSIONS)} migrations applied (no migration history)" in out
    assert "no migration history" in out
    # Every access problem would be listed; the migrations have none.
    assert "Row Level Security" not in out and "has access" not in out


def test_the_session_refuses_writes(local: None, monkeypatch: pytest.MonkeyPatch) -> None:
    def write(connection: Connection) -> list[str]:
        connection.execute("create table public.check_access_write (id int)")
        return []

    monkeypatch.setattr(check_access, "access_problems", write)
    url = get_settings().database_url.get_secret_value()
    with (
        check_access.connect_read_only(url) as connection,
        pytest.raises(psycopg.errors.ReadOnlySqlTransaction),
    ):
        check_access.check(connection)
    with psycopg.connect(url) as connection:
        exists = connection.execute("select to_regclass('public.check_access_write')").fetchone()
    assert exists == (None,)


def test_a_writable_session_is_not_checked(local: None) -> None:
    url = get_settings().database_url.get_secret_value()
    with (
        psycopg.connect(url) as connection,
        pytest.raises(check_access.NotReadOnlyError),
    ):
        check_access.check(connection)


def test_a_complete_history_has_no_problem(connection: Connection) -> None:
    _history(connection, VERSIONS)
    lines, problems = check_access.migration_lines(connection)
    assert lines == [f"{len(VERSIONS)} of {len(VERSIONS)} migrations applied"]
    assert problems == []


def test_missing_and_unknown_versions_are_problems(connection: Connection) -> None:
    _history(connection, [*VERSIONS[:25], "29991231000000"])
    lines, problems = check_access.migration_lines(connection)
    assert lines[0] == f"25 of {len(VERSIONS)} migrations applied"
    assert VERSIONS[25] in lines[1]
    assert f"{len(VERSIONS) - 25} migrations are not applied" in problems
    assert "the database has a version without a file: 29991231000000" in problems


@pytest.fixture
def hosted(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[Any]]:
    monkeypatch.setenv("DATABASE_URL", HOSTED)
    monkeypatch.setenv("ENVIRONMENT", "local")
    monkeypatch.delenv(OPT_IN, raising=False)
    connects: list[Any] = []

    def connect(*args: Any, **kwargs: Any) -> None:
        connects.append(args)
        raise psycopg.OperationalError("not connecting in a test")

    monkeypatch.setattr(psycopg, "connect", connect)
    get_settings.cache_clear()
    yield connects
    get_settings.cache_clear()


def test_a_remote_database_is_refused_without_the_opt_in(
    hosted: list[Any], capsys: pytest.CaptureFixture[str]
) -> None:
    assert check_access.main([]) == 2
    err = capsys.readouterr().err
    assert "not local" in err
    assert "secret" not in err
    assert hosted == []


def test_the_opt_in_must_name_the_exact_host(
    hosted: list[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(OPT_IN, "supabase.com")
    assert check_access.main([]) == 2
    assert hosted == []


def test_the_opt_in_lets_it_reach_the_named_host(
    hosted: list[Any], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv(OPT_IN, "aws-0-eu-central-1.pooler.supabase.com")
    assert check_access.main([]) == 2  # The fake connection fails: nothing is reached.
    assert len(hosted) == 1
    assert "secret" not in capsys.readouterr().err
