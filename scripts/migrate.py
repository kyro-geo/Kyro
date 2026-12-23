"""Apply the new files of supabase/migrations to the database in DATABASE_URL.

Usage: uv run python scripts/migrate.py [--dry-run]

Refuses a database that is not on this computer unless ALLOW_REMOTE_DATABASE_HOST names its
host for this one command (kyro_api/dbguard.py), for example when applying them to the main database.

Each file runs in its own transaction and is recorded in the table that the Supabase CLI also
uses, so either tool can continue after the other. Safe to run again, and by two people at once.
"""

import argparse
import sys
from pathlib import Path

import psycopg
from kyro_api.dbguard import RemoteDatabaseError, require_local_database
from kyro_api.settings import get_settings
from pydantic import ValidationError

MIGRATIONS = Path(__file__).resolve().parent.parent / "supabase" / "migrations"
LOCK = 5_201_017  # Any fixed number: it only has to be the same in every run.


class MigrationError(Exception):
    pass


def migrate(url: str, directory: Path = MIGRATIONS, *, dry_run: bool = False) -> list[str]:
    """Return the names of the files that were applied, or with `dry_run` would be."""
    files = {file.name[:14]: file for file in sorted(directory.glob("*.sql"))}
    with psycopg.connect(url, autocommit=True) as connection:
        connection.execute("select pg_advisory_lock(%s)", (LOCK,))
        applied = applied_versions(connection)
        if unknown := sorted(applied - files.keys()):
            raise MigrationError(f"the database has versions without a file: {', '.join(unknown)}")
        pending = [version for version in files if version not in applied]
        if applied and pending and pending[0] < max(applied):
            raise MigrationError(f"{files[pending[0]].name} is older than {max(applied)}")
        if not dry_run:
            for version in pending:
                apply(connection, version, files[version])
        return [files[version].name for version in pending]


def applied_versions(connection: psycopg.Connection) -> set[str]:
    table = connection.execute(
        "select to_regclass('supabase_migrations.schema_migrations')"
    ).fetchone()
    if table is None or table[0] is None:
        return set()
    rows = connection.execute("select version from supabase_migrations.schema_migrations")
    return {version for (version,) in rows}


def apply(connection: psycopg.Connection, version: str, file: Path) -> None:
    text = file.read_text(encoding="utf-8")
    try:
        with connection.transaction():
            connection.execute("create schema if not exists supabase_migrations")
            connection.execute(
                "create table if not exists supabase_migrations.schema_migrations "
                "(version text primary key, statements text[], name text)"
            )
            connection.execute(text.encode())
            connection.execute(
                "insert into supabase_migrations.schema_migrations (version, statements, name) "
                "values (%s, %s, %s)",
                (version, [text], file.stem[15:]),
            )
    except psycopg.Error as error:
        raise MigrationError(f"{file.name}: {error}") from error


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="list the files, change nothing")
    dry_run = parser.parse_args().dry_run
    try:
        # The settings refuse a remote address with ENVIRONMENT=local before this guard (D-105).
        url = get_settings().database_url.get_secret_value()
        require_local_database(url, purpose="migrations")
        names = migrate(url, dry_run=dry_run)
    except (MigrationError, RemoteDatabaseError, ValidationError) as error:
        print(error, file=sys.stderr)
        return 1
    verb = "would apply" if dry_run else "applied"
    print("\n".join(f"{verb} {name}" for name in names) or "nothing to apply")
    return 0


if __name__ == "__main__":
    sys.exit(main())
