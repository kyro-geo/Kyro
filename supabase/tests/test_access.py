"""The check that runs in CI must notice each way to leave a table open."""

from typing import Any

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


def test_the_server_must_see_who_has_a_second_factor(connection: Connection) -> None:
    assert not [p for p in access_problems(connection) if p.startswith("auth.")]
    connection.execute("alter table auth.mfa_factors rename to elsewhere")
    problems = access_problems(connection)
    assert "auth.mfa_factors: does not exist, so the API refuses every request" in problems
