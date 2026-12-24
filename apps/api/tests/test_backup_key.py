"""A second Anthropic key takes over when the first is refused (D-112). Calls nothing."""

import logging
from collections.abc import Callable

import httpx2
import pytest
from kyro_api.improve.writer import Writer
from kyro_api.measure import registry, structured
from kyro_api.measure.claude import Claude
from kyro_api.measure.provider import JsonApi, ProviderError
from kyro_api.measure.structured import ClaudeStructured
from kyro_api.settings import Settings
from pydantic import SecretStr

Replies = dict[str, Callable[[], httpx2.Response]]


def status(code: int, **headers: str) -> Callable[[], httpx2.Response]:
    return lambda: httpx2.Response(code, json={"ok": code == 200}, headers=headers)


def lost() -> httpx2.Response:
    raise httpx2.ReadTimeout("lost")


def api(replies: Replies, *, backup: bool = True) -> tuple[JsonApi, list[str]]:
    used: list[str] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        used.append(request.headers["x-api-key"])
        assert request.headers["anthropic-version"] == "v"
        return replies[used[-1]]()

    return JsonApi(
        "https://api.example.test",
        {"x-api-key": "first", "anthropic-version": "v"},
        transport=httpx2.MockTransport(handler),
        backup_headers={"x-api-key": "second"} if backup else None,
    ), used


@pytest.mark.parametrize("code", [400, 401, 402, 403, 429])
def test_a_refused_key_gives_way_to_the_other(code: int, caplog: pytest.LogCaptureFixture) -> None:
    client, used = api({"first": status(code), "second": status(200)})
    with caplog.at_level(logging.WARNING):
        assert client.post({}) == {"ok": True}
    assert used == ["first", "second"]
    assert "now using key 2" in caplog.text
    # The key that works stays in use.
    client.post({})
    assert used == ["first", "second", "second"]


def test_the_first_key_is_used_again_when_the_second_is_refused() -> None:
    replies: Replies = {"first": status(401), "second": status(200)}
    client, used = api(replies)
    client.post({})
    replies |= {"first": status(200), "second": status(401)}
    client.post({})
    assert used == ["first", "second", "second", "first"]


@pytest.mark.parametrize("reply", [status(500), status(529), lost])
def test_a_fault_that_is_not_about_the_key_is_not_sent_twice(
    reply: Callable[[], httpx2.Response],
) -> None:
    client, used = api({"first": reply, "second": status(200)})
    with pytest.raises(ProviderError):
        client.post({})
    assert used == ["first"]


@pytest.mark.parametrize("limited", ["first", "second"])
def test_when_both_are_refused_the_limit_that_passes_is_reported(limited: str) -> None:
    replies: Replies = {"first": status(401), "second": status(401)}
    replies[limited] = status(429, **{"retry-after": "7"})
    client, used = api(replies)
    with pytest.raises(ProviderError) as caught:
        client.post({})
    assert (caught.value.code, caught.value.wait) == ("provider_rate_limit", 7)
    assert used == ["first", "second"]


def test_without_a_second_key_one_request_is_sent() -> None:
    client, used = api({"first": status(401)}, backup=False)
    with pytest.raises(ProviderError) as caught:
        client.post({})
    assert caught.value.code == "provider_access_denied"
    assert used == ["first"]


def test_every_claude_client_takes_the_second_key(monkeypatch: pytest.MonkeyPatch) -> None:
    given: list[object] = []
    real = JsonApi.__init__

    def spy(self: JsonApi, *args: object, **kwargs: object) -> None:
        given.append(kwargs.get("backup_headers"))
        real(self, *args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(JsonApi, "__init__", spy)
    settings = Settings(
        _env_file=None,
        anthropic_api_key=SecretStr("first"),
        anthropic_api_key_2=SecretStr("second"),
    )
    assert isinstance(registry.build("claude", settings), Claude)
    assert isinstance(structured.build(settings), ClaudeStructured)
    Writer("first", "claude-sonnet-5-5", backup_key="second")
    assert given == [{"x-api-key": "second"}] * 3
