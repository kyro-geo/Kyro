"""Liveness and readiness. Neither response reveals addresses or error details."""

from typing import Annotated, Literal

import psycopg
import redis
import structlog
from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel

from kyro_api.settings import Settings, get_settings

CHECK_TIMEOUT_SECONDS = 2

log = structlog.stdlib.get_logger(__name__)
router = APIRouter(prefix="/api", tags=["operations"])

CheckResult = Literal["ok", "unavailable"]


class Health(BaseModel):
    status: Literal["ok"]


class Readiness(BaseModel):
    status: CheckResult
    database: CheckResult
    redis: CheckResult


def check_database(settings: Settings) -> CheckResult:
    try:
        with psycopg.connect(
            settings.database_url.get_secret_value(), connect_timeout=CHECK_TIMEOUT_SECONDS
        ) as connection:
            connection.execute("select 1")
    except psycopg.Error as error:
        log.warning("database_unavailable", error_type=type(error).__name__)
        return "unavailable"
    return "ok"


def check_redis(settings: Settings) -> CheckResult:
    client = redis.Redis.from_url(
        settings.redis_url.get_secret_value(),
        socket_connect_timeout=CHECK_TIMEOUT_SECONDS,
        socket_timeout=CHECK_TIMEOUT_SECONDS,
    )
    try:
        client.ping()
    except redis.RedisError as error:
        log.warning("redis_unavailable", error_type=type(error).__name__)
        return "unavailable"
    finally:
        client.close()
    return "ok"


@router.get("/health", operation_id="getHealth")
def get_health() -> Health:
    """The process is running. Does not look at other services."""
    return Health(status="ok")


@router.get(
    "/ready",
    operation_id="getReadiness",
    responses={503: {"model": Readiness, "description": "A service the API needs is down"}},
)
def get_readiness(
    response: Response, settings: Annotated[Settings, Depends(get_settings)]
) -> Readiness:
    """The process can do useful work: the database and Redis both answer."""
    database, cache = check_database(settings), check_redis(settings)
    ready = database == cache == "ok"
    if not ready:
        response.status_code = 503
    return Readiness(status="ok" if ready else "unavailable", database=database, redis=cache)
