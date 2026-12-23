"""Check supabase/migrations: names, forward-only history, that all apply, and who has access.

Usage: uv run python scripts/check_migrations.py [--base origin/main]

Needs an empty local database (infra/docker-compose.yml). Everything runs in one transaction
that is rolled back, so the database is left as it was.
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path

import psycopg
from check_access import access_problems
from kyro_api.dbguard import RemoteDatabaseError, require_local_database
from kyro_api.settings import get_settings
from psycopg.pq import TransactionStatus
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parent.parent
MIGRATIONS = "supabase/migrations"
NAME = re.compile(r"(\d{14})_[a-z0-9_]+\.sql")


def name_problems(names: list[str]) -> list[str]:
    problems = [f"{name}: use <14-digit timestamp>_<name>.sql" for name in names if not valid(name)]
    versions = [name[:14] for name in names if valid(name)]
    problems += [f"{v}: version used twice" for v in sorted(set(versions)) if versions.count(v) > 1]
    return problems


def valid(name: str) -> bool:
    return NAME.fullmatch(name) is not None


def history_problems(name_status: str, newest_on_base: str) -> list[str]:
    """`name_status` is the output of `git diff --name-status --no-renames`."""
    problems = []
    for line in name_status.splitlines():
        status, path = line.split("\t")
        name = Path(path).name
        if not name.endswith(".sql"):
            continue
        if status != "A":
            problems.append(f"{name}: already on the base branch; add a new migration instead")
        elif name[:14] <= newest_on_base:
            problems.append(f"{name}: must be newer than {newest_on_base} on the base branch")
    return problems


def git(*args: str) -> str:
    command = ["git", "-C", str(ROOT), *args]
    return subprocess.run(command, check=True, capture_output=True, text=True).stdout  # noqa: S603


def apply_and_roll_back(files: list[Path]) -> list[str]:
    try:
        settings = get_settings()
    except ValidationError as error:  # D-105: a remote address with ENVIRONMENT=local
        return [str(error)]
    url = settings.database_url.get_secret_value()
    if settings.environment != "local":
        return ["refusing to run against a database that is not local"]
    try:
        require_local_database(url, purpose="the migration check")
    except RemoteDatabaseError as error:
        return [str(error)]
    with psycopg.connect(url) as connection:
        for file in files:
            try:
                connection.execute(file.read_bytes())
            except psycopg.Error as error:
                return [f"{file.name}: {error}"]
            if connection.info.transaction_status != TransactionStatus.INTRANS:
                return [f"{file.name}: must not contain BEGIN, COMMIT or ROLLBACK"]
        problems = access_problems(connection)
        connection.rollback()
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="origin/main")
    base = parser.parse_args().base

    files = sorted((ROOT / MIGRATIONS).glob("*.sql"))
    on_base = git("ls-tree", "--name-only", base, f"{MIGRATIONS}/").splitlines()
    newest = max((Path(p).name[:14] for p in on_base if p.endswith(".sql")), default="")
    changes = git("diff", "--name-status", "--no-renames", f"{base}...HEAD", "--", MIGRATIONS)

    problems = name_problems([file.name for file in files]) + history_problems(changes, newest)
    if not problems:
        problems = apply_and_roll_back(files)
    print("\n".join(problems) if problems else f"{len(files)} migrations apply; access is closed")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
