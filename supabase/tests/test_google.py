"""The tables of Google data (D-052): what customers can read, and what only the server sees."""

from datetime import date
from typing import Any

import psycopg
import pytest
from kyro_api.db import ACT_AS_USER
from psycopg import errors
from seed import Account, insert

Connection = psycopg.Connection[Any]


def act_as(connection: Connection, account: Account) -> None:
    connection.execute(ACT_AS_USER, {"user_id": str(account.user_id)})


def test_customers_never_reach_tokens_or_states(connection: Connection, account: Account) -> None:
    act_as(connection, account)
    for table in ("google_tokens", "oauth_states"):
        with pytest.raises(errors.InsufficientPrivilege), connection.transaction():
            connection.execute(f"select * from public.{table}")  # noqa: S608 - fixed names


@pytest.mark.parametrize(
    "table", ["google_connections", "gsc_daily", "gsc_countries", "gsc_metrics", "ga4_daily"]
)
def test_customers_read_but_never_write(
    connection: Connection, account: Account, table: str
) -> None:
    act_as(connection, account)
    assert connection.execute(f"select count(*) from public.{table}").fetchone() == (1,)  # noqa: S608
    with pytest.raises(errors.InsufficientPrivilege), connection.transaction():
        connection.execute(f"delete from public.{table}")  # noqa: S608


def test_one_connection_per_brand_and_product(connection: Connection, account: Account) -> None:
    with pytest.raises(errors.UniqueViolation), connection.transaction():
        insert(connection, "google_connections", brand_id=account.brand_id, provider="gsc")
    insert(connection, "google_connections", brand_id=account.brand_id, provider="ga4")


def test_an_active_connection_has_a_property(connection: Connection, account: Account) -> None:
    with pytest.raises(errors.CheckViolation), connection.transaction():
        insert(
            connection,
            "google_connections",
            brand_id=account.brand_id,
            provider="ga4",
            status="active",
        )


def test_a_day_is_stored_once(connection: Connection, account: Account) -> None:
    day = connection.execute("select date from gsc_daily").fetchone()
    assert day is not None
    with pytest.raises(errors.UniqueViolation), connection.transaction():
        insert(
            connection, "gsc_daily", brand_id=account.brand_id, date=day[0], clicks=1, impressions=1
        )


@pytest.mark.parametrize("country", ["pak", "PK", "PAKI"])
def test_search_console_countries_are_alpha_3(
    connection: Connection, account: Account, country: str
) -> None:
    with pytest.raises(errors.CheckViolation), connection.transaction():
        insert(
            connection,
            "gsc_countries",
            brand_id=account.brand_id,
            date=date(2026, 12, 1),
            country=country,
            clicks=0,
            impressions=0,
        )


def test_a_token_must_be_encrypted_bytes(connection: Connection, account: Account) -> None:
    connection.execute("delete from google_tokens")
    with pytest.raises(errors.CheckViolation), connection.transaction():
        insert(
            connection,
            "google_tokens",
            brand_id=account.brand_id,
            ciphertext=b"too short",
            key_id="k",
            scopes=[],
        )


def test_deleting_the_brand_deletes_its_google_rows(
    connection: Connection, account: Account
) -> None:
    connection.execute("delete from brands where id = %s", (account.brand_id,))
    for table in (
        "google_connections",
        "google_tokens",
        "oauth_states",
        "gsc_daily",
        "gsc_countries",
        "gsc_metrics",
        "ga4_daily",
        "ga4_metrics",
    ):
        row = connection.execute(
            f"select count(*) from public.{table} where brand_id = %s",  # noqa: S608
            (account.brand_id,),
        ).fetchone()
        assert row == (0,), table
