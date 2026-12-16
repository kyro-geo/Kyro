from typing import Any

import psycopg
import pytest
from kyro_api.db import ACT_AS_USER
from psycopg import errors
from seed import Account, create_user, insert, seed_account

Connection = psycopg.Connection[Any]


def test_sign_up_creates_a_profile(connection: Connection) -> None:
    user_id = create_user(connection)
    assert connection.execute(
        "select timezone from profiles where id = %s", (user_id,)
    ).fetchone() == ("UTC",)


def test_one_live_brand_per_domain(connection: Connection, account: Account) -> None:
    brand = {"user_id": account.user_id, "domain": "shop.example"}
    with pytest.raises(errors.UniqueViolation), connection.transaction():
        insert(connection, "brands", **brand)
    connection.execute("update brands set status = 'archived', archived_at = now()")
    insert(connection, "brands", **brand)


@pytest.mark.parametrize("domain", ["https://shop.example", "Shop.example", "shop", "a b.example"])
def test_domains_are_stored_in_one_form(
    connection: Connection, account: Account, domain: str
) -> None:
    with pytest.raises(errors.CheckViolation):
        insert(connection, "brands", user_id=account.user_id, domain=domain)


def test_one_active_crawl_per_site(connection: Connection, account: Account) -> None:
    crawl = {"brand_id": account.brand_id, "trigger": "manual", "page_limit": 10}
    with pytest.raises(errors.UniqueViolation), connection.transaction():
        insert(connection, "crawls", **crawl)
    connection.execute("update crawls set status = 'failed'")
    insert(connection, "crawls", **crawl)


def test_deleting_a_crawl_keeps_its_pages(connection: Connection, account: Account) -> None:
    connection.execute("delete from crawls where brand_id = %s", (account.brand_id,))
    assert connection.execute(
        "select brand_id, last_crawl_id from pages where brand_id = %s", (account.brand_id,)
    ).fetchall() == [(account.brand_id, None)]


def test_search_finds_the_users_passages_among_many_closer_ones(
    connection: Connection, account: Account
) -> None:
    """A vector index would return nothing here, because the policy applies after it (D-025)."""
    other = seed_account(connection, "b")
    connection.execute(
        "insert into passages (brand_id, page_id, stable_id, text, content_hash, embedding) "
        "select brand_id, id, 'n' || n, 'near', 'h', %s from pages, generate_series(1, 2000) n "
        "where brand_id = %s",
        (str([0.1] * 384), other.brand_id),
    )
    connection.execute(
        "update passages set embedding = %s where brand_id = %s",
        (str([0.1, -0.1] * 192), account.brand_id),
    )
    connection.execute("analyze passages")
    connection.execute(ACT_AS_USER, {"user_id": str(account.user_id)})
    nearest = connection.execute(
        "select text from passages order by embedding <=> %s limit 5", (str([0.1] * 384),)
    ).fetchall()
    assert nearest == [("Open on Sundays",)]
