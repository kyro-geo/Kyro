from typing import Any

import psycopg
import pytest
from kyro_api.db import ACT_AS_USER
from psycopg import errors
from seed import Account, create_user, insert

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


def test_similar_passages_can_be_searched_as_the_user(
    connection: Connection, account: Account
) -> None:
    connection.execute(ACT_AS_USER, {"user_id": str(account.user_id)})
    nearest = connection.execute(
        "select text from passages order by embedding <=> %s limit 1", (str([0.1] * 384),)
    ).fetchone()
    assert nearest == ("Open on Sundays",)
