"""The scripts that reach a database refuse a hosted one before connecting (kyro_api/dbguard.py)."""

from collections.abc import Iterator
from typing import Any

import check_migrations
import export_answers
import grant_admin
import migrate
import psycopg
import pytest
from kyro_api.dbguard import OPT_IN
from kyro_api.settings import get_settings

HOSTED = "postgresql://postgres.abcd:secret@aws-0-eu-central-1.pooler.supabase.com:6543/postgres"


@pytest.fixture(autouse=True)
def hosted(monkeypatch: pytest.MonkeyPatch) -> Iterator[list[Any]]:
    """DATABASE_URL points at a hosted database, as in the `.env` that started this guard."""
    monkeypatch.setenv("DATABASE_URL", HOSTED)
    monkeypatch.setenv("ENVIRONMENT", "local")
    monkeypatch.delenv(OPT_IN, raising=False)
    connects: list[Any] = []

    def connect(*args: Any, **kwargs: Any) -> None:
        connects.append(args)
        raise AssertionError("connected to a database")

    monkeypatch.setattr(psycopg, "connect", connect)
    get_settings.cache_clear()
    yield connects
    get_settings.cache_clear()


def test_the_migration_check_refuses(hosted: list[Any]) -> None:
    problems = check_migrations.apply_and_roll_back([])
    assert problems and "not local" in problems[0]
    assert hosted == []


def test_migrate_refuses(
    hosted: list[Any], monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("sys.argv", ["migrate.py", "--dry-run"])
    assert migrate.main() == 1
    assert "not local" in capsys.readouterr().err
    assert hosted == []


def test_grant_admin_refuses(hosted: list[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("sys.argv", ["grant_admin.py", "a@example.com", "viewer"])
    with pytest.raises(SystemExit, match="not local"):
        grant_admin.main()
    assert hosted == []


def test_export_answers_refuses(hosted: list[Any], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("sys.argv", ["export_answers.py"])
    with pytest.raises(SystemExit, match="not local"):
        export_answers.main()
    assert hosted == []


def test_the_opt_in_lets_migrate_reach_the_named_host(
    hosted: list[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(OPT_IN, "aws-0-eu-central-1.pooler.supabase.com")
    monkeypatch.setattr("sys.argv", ["migrate.py", "--dry-run"])
    with pytest.raises(AssertionError, match="connected"):
        migrate.main()
    assert len(hosted) == 1
