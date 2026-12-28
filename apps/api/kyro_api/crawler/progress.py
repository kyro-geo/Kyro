"""How far a running crawl is, for the customer who waits (D-145).

Kept in Redis, which the API and the worker share, and not in Postgres: it changes with every page
and is worth nothing afterwards. Without Redis the screen shows the crawl without its steps.
"""

import json
from collections.abc import Callable
from functools import lru_cache
from typing import Any, Literal
from uuid import UUID

import redis
from pydantic import BaseModel, ValidationError

from kyro_api.settings import get_settings

KEEP_SECONDS = 1_200  # As long as a crawl counts as running.
MAX_PAGE_CHARACTERS = 200

Stage = Literal["starting", "reading", "understanding", "saving"]
# The stage, how much of it is done, of how much, and the page read last.
Tell = Callable[[Stage, int, int, str | None], None]


class CrawlProgress(BaseModel):
    stage: Stage
    done: int
    total: int  # Of what is known so far: reading a page can find more pages.
    page: str | None  # The path of the page read last. Text from the site, never trusted.


def silent(stage: Stage, done: int, total: int, page: str | None) -> None:
    """For callers that nobody watches."""


@lru_cache
def _client() -> Any:
    return redis.Redis.from_url(
        get_settings().redis_url.get_secret_value(), socket_timeout=0.5, socket_connect_timeout=0.5
    )


def _key(crawl_id: UUID | str) -> str:
    return f"kyro:crawl-progress:{crawl_id}"


def teller(crawl_id: UUID) -> Tell:
    """Never raises: a crawl must not fail because its progress could not be written."""

    def tell(stage: Stage, done: int, total: int, page: str | None) -> None:
        page = page[:MAX_PAGE_CHARACTERS] if page else None
        found = CrawlProgress(stage=stage, done=done, total=total, page=page)
        try:
            _client().set(_key(crawl_id), found.model_dump_json(), ex=KEEP_SECONDS)
        except redis.RedisError:
            pass

    return tell


def progress_of(crawl_id: UUID | str) -> CrawlProgress | None:
    try:
        stored = _client().get(_key(crawl_id))
        return CrawlProgress.model_validate(json.loads(stored)) if stored else None
    except (redis.RedisError, ValueError, ValidationError):
        return None
