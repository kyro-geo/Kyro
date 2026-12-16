"""Made-up rows for two accounts: at least one row in every table that customers can reach."""

from dataclasses import dataclass
from typing import Any
from uuid import UUID, uuid4

import psycopg


@dataclass(frozen=True)
class Account:
    user_id: UUID
    brand_id: UUID


def insert(connection: psycopg.Connection[Any], table: str, **values: object) -> UUID:
    """Insert a row and return its first column, which is the ID in most tables."""
    query = psycopg.sql.SQL("insert into public.{} ({}) values ({}) returning *").format(
        psycopg.sql.Identifier(table),
        psycopg.sql.SQL(", ").join(map(psycopg.sql.Identifier, values)),
        psycopg.sql.SQL(", ").join(psycopg.sql.Placeholder() * len(values)),
    )
    row = connection.execute(query, list(values.values())).fetchone()
    assert row is not None
    identifier: UUID = row[0]
    return identifier


def create_user(connection: psycopg.Connection[Any]) -> UUID:
    user_id = uuid4()
    connection.execute(
        "insert into auth.users (id, email) values (%s, %s)", (user_id, f"{user_id}@example.test")
    )
    return user_id


def seed_account(connection: psycopg.Connection[Any], label: str) -> Account:
    """Both accounts use the same site, so nothing but ownership tells their rows apart."""
    user_id = create_user(connection)
    brand = insert(connection, "brands", user_id=user_id, domain="shop.example")
    competitor = insert(connection, "competitors", brand_id=brand, domain="rival.example")
    crawl = insert(connection, "crawls", brand_id=brand, trigger="setup", page_limit=10)
    insert(
        connection,
        "crawls",
        brand_id=brand,
        competitor_id=competitor,
        trigger="setup",
        page_limit=10,
    )
    page = insert(
        connection,
        "pages",
        brand_id=brand,
        last_crawl_id=crawl,
        url="https://shop.example/",
        text=f"Text of account {label}",
    )
    insert(connection, "page_diagnostics", brand_id=brand, page_id=page, crawl_id=crawl)
    insert(
        connection,
        "passages",
        brand_id=brand,
        page_id=page,
        stable_id="p1",
        text="Open on Sundays",
        content_hash="h",
        embedding=str([0.1] * 384),
    )
    return Account(user_id, brand)
