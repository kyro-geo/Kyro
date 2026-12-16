"""scripts/migrate.py, on a new empty database of the test server."""

from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from conftest import URL
from migrate import MigrationError, migrate


@pytest.fixture
def empty_database(database_url: str) -> Iterator[str]:
    name = f"migrate_{uuid4().hex}"
    with psycopg.connect(database_url, autocommit=True) as connection:
        connection.execute(f"create database {name}")
        yield psycopg.conninfo.make_conninfo(URL, dbname=name)
        connection.execute(f"drop database {name}")


def write(directory: Path, name: str, text: str) -> None:
    (directory / name).write_text(text, encoding="utf-8")


def test_applies_each_file_once_and_in_order(empty_database: str, tmp_path: Path) -> None:
    write(tmp_path, "20260101000000_one.sql", "create table t (id int);")
    write(tmp_path, "20260102000000_two.sql", "insert into t values (1);")
    names = ["20260101000000_one.sql", "20260102000000_two.sql"]
    assert migrate(empty_database, tmp_path, dry_run=True) == names
    assert migrate(empty_database, tmp_path) == names
    assert migrate(empty_database, tmp_path) == []
    with psycopg.connect(empty_database) as connection:
        assert connection.execute("select count(*) from t").fetchone() == (1,)


def test_a_failed_file_changes_nothing_and_can_be_repaired(
    empty_database: str, tmp_path: Path
) -> None:
    write(tmp_path, "20260101000000_one.sql", "create table t (id int); select 1 / 0;")
    with pytest.raises(MigrationError, match="division by zero"):
        migrate(empty_database, tmp_path)
    write(tmp_path, "20260101000000_one.sql", "create table t (id int);")
    assert migrate(empty_database, tmp_path) == ["20260101000000_one.sql"]


def test_refuses_a_history_that_does_not_match(empty_database: str, tmp_path: Path) -> None:
    write(tmp_path, "20260102000000_two.sql", "select 1;")
    migrate(empty_database, tmp_path)
    write(tmp_path, "20260101000000_one.sql", "select 1;")
    with pytest.raises(MigrationError, match="older than 20260102000000"):
        migrate(empty_database, tmp_path)
    (tmp_path / "20260102000000_two.sql").unlink()
    with pytest.raises(MigrationError, match="without a file: 20260102000000"):
        migrate(empty_database, tmp_path)
