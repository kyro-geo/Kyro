"""Cloudflare Turnstile before a free scan (D-113). Cloudflare is never called here."""

import json
import re
from collections.abc import Callable
from pathlib import Path
from urllib.parse import parse_qs

import httpx2
import pytest
from fastapi import HTTPException
from kyro_api.human_check import TEST_SECRET, TEST_SECRETS, secret_of, verify
from kyro_api.settings import Settings
from kyro_api.terms import TERMS_VERSION
from pydantic import SecretStr

HOSTED = {
    "human_check_enabled": True,
    "environment": "production",
    "database_url": SecretStr("postgresql://user:pass@db.example.test:5432/kyro"),
    "redis_url": SecretStr("rediss://redis.example.test:6379/0"),
}


def settings(key: str = "", **values: object) -> Settings:
    fields = {"turnstile_secret_key": SecretStr(key)} | values
    return Settings(_env_file=None, **fields)  # type: ignore[arg-type]


def answers(body: object, status: int = 200) -> tuple[httpx2.MockTransport, list[dict[str, str]]]:
    seen: list[dict[str, str]] = []

    def handle(request: httpx2.Request) -> httpx2.Response:
        assert str(request.url) == "https://challenges.cloudflare.com/turnstile/v0/siteverify"
        seen.append({k: v[0] for k, v in parse_qs(request.content.decode()).items()})
        return httpx2.Response(status, content=json.dumps(body))

    return httpx2.MockTransport(handle), seen


def refusal(action: Callable[[], None]) -> tuple[int, str]:
    with pytest.raises(HTTPException) as caught:
        action()
    detail = caught.value.detail
    assert isinstance(detail, dict)
    return caught.value.status_code, detail["code"]


def test_a_local_server_uses_the_published_test_key() -> None:
    assert secret_of(settings()) == TEST_SECRET
    assert secret_of(settings("a-real-key")) == "a-real-key"


@pytest.mark.parametrize("key", ["", "  ", *sorted(TEST_SECRETS)])
def test_a_hosted_server_never_runs_without_a_real_key(key: str) -> None:
    transport, seen = answers({"success": True})
    hosted = settings(key, **HOSTED)
    assert secret_of(hosted) is None
    assert refusal(lambda: verify("a-token", hosted, transport=transport)) == (
        503,
        "human_check_unavailable",
    )
    assert seen == []


def test_the_check_is_off_on_a_hosted_server_until_it_is_turned_on() -> None:
    transport, seen = answers({"success": False})
    verify(None, settings(**HOSTED | {"human_check_enabled": False}), transport=transport)
    assert seen == []


def test_a_hosted_server_with_a_real_key_asks_cloudflare() -> None:
    transport, seen = answers({"success": True, "error-codes": []})
    verify("a-token", settings("a-real-key", **HOSTED), transport=transport)
    assert seen == [{"secret": "a-real-key", "response": "a-token"}]


@pytest.mark.parametrize("token", [None, "", "x" * 2049])
def test_a_missing_or_oversized_token_is_refused_without_asking(token: str | None) -> None:
    transport, seen = answers({"success": True})
    assert refusal(lambda: verify(token, settings("k"), transport=transport)) == (
        400,
        "human_check_failed",
    )
    assert seen == []


@pytest.mark.parametrize(
    "body",
    [
        {"success": False, "error-codes": ["timeout-or-duplicate"]},
        {"success": "true"},
        {"success": 1},
        {},
        [],
        None,
    ],
)
def test_anything_but_a_clear_yes_is_refused(body: object) -> None:
    transport, _ = answers(body)
    assert refusal(lambda: verify("t", settings("k"), transport=transport)) == (
        400,
        "human_check_failed",
    )


def test_an_unreachable_cloudflare_refuses() -> None:
    def broken(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("down", request=request)

    def nonsense(_: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(502, content="<html>")

    for handler in (broken, nonsense):
        transport = httpx2.MockTransport(handler)
        assert refusal(lambda t=transport: verify("t", settings("k"), transport=t)) == (  # type: ignore[misc]
            503,
            "human_check_unavailable",
        )


def test_the_web_app_and_the_api_know_the_same_terms() -> None:
    web = Path(__file__).parents[2] / "web"
    found = re.search(r'TERMS_VERSION = "([^"]+)"', (web / "lib/terms.ts").read_text("utf-8"))
    assert found and found[1] == TERMS_VERSION
