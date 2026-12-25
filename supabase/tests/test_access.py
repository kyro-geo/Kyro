"""The check that runs in CI must notice each way to leave a table open."""

from typing import Any

import check_access
import psycopg
import pytest
from check_access import access_problems

Connection = psycopg.Connection[Any]
TABLE = "create table public.leak (id uuid, brand_id uuid);"
SECURED = TABLE + "alter table public.leak enable row level security;"


def test_the_migrations_have_no_problem(connection: Connection) -> None:
    assert access_problems(connection) == []


@pytest.mark.parametrize(
    ("statement", "problem"),
    [
        (TABLE, "Row Level Security is off"),
        (SECURED, "has no policy"),
        (SECURED + "create policy p on public.leak using (true);", "role other than kyro_user"),
        (SECURED + "grant select on public.leak to anon;", "anon has access"),
        (SECURED + "grant update (id) on public.leak to authenticated;", "authenticated has"),
        (
            SECURED + "create policy p on public.leak for update to kyro_user using (true);",
            "unknown condition",
        ),
        (SECURED + "grant all on public.leak to kyro_user;", "may truncate it"),
        ("create schema leak;", "does not cover it"),
        ("create view public.leak as select * from public.brands;", "security_invoker"),
        (
            "create function public.leak() returns int language sql as 'select 1';"
            "grant execute on function public.leak() to public;",
            "anon can call it",
        ),
        (
            "create function private.leak() returns int "
            "security definer language sql as 'select 1'",
            "empty search_path",
        ),
    ],
)
def test_problems_are_found(connection: Connection, statement: str, problem: str) -> None:
    connection.execute(statement)
    found = access_problems(connection)
    assert any("leak" in line and problem in line for line in found), found


def test_the_private_schema_stays_closed(connection: Connection) -> None:
    connection.execute("grant usage on schema private to anon")
    assert access_problems(connection) == ["schema private: anon can use it"]


def test_new_functions_are_closed_by_default(connection: Connection) -> None:
    connection.execute("create function public.f() returns int language sql as 'select 1'")
    assert access_problems(connection) == []


def test_the_server_must_see_who_has_a_second_factor(
    connection: Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert check_access.sign_in_problems(connection) == []
    # The tests may not change auth tables, so they ask for a right and a table that are missing.
    query = check_access.SIGN_IN.replace("'mfa_factors', 'delete'", "'mfa_factors', 'truncate'")
    monkeypatch.setattr(check_access, "SIGN_IN", query)
    connection.execute("set local role authenticator")
    assert "auth.mfa_factors: the server's role cannot use it" in check_access.sign_in_problems(
        connection
    )
    connection.execute("reset role")
    monkeypatch.setattr(check_access, "SIGN_IN", query.replace("'mfa_factors'", "'elsewhere'"))
    problems = check_access.sign_in_problems(connection)
    assert problems == ["auth.elsewhere: does not exist, so the API refuses every request"]
