"""The assistant's adapter for OpenRouter (D-143). Replies are made up in the documented format."""

import json
from decimal import Decimal
from typing import Any

import httpx2
import pytest
from kyro_api import assistant
from kyro_api.assistant.openrouter import URL, OpenRouter
from kyro_api.improve.writer import schema
from kyro_api.measure.provider import ProviderError
from kyro_api.settings import Settings

MODEL = "anthropic/claude-haiku-5.5"
GOOD = {"outcome": "answered", "answer": "Hello.", "screen": "none"}


def reply(
    content: str | None = json.dumps(GOOD), stop: str = "stop", **more: Any
) -> dict[str, Any]:
    return {
        "id": "gen-1",
        "model": MODEL,
        "choices": [{"finish_reason": stop, "message": {"role": "assistant", "content": content}}],
        "usage": {"prompt_tokens": 3_000, "completion_tokens": 400, "cost": 0.0006},
    } | more


def call(body: dict[str, Any], status: int = 200) -> tuple[Any, httpx2.Request]:
    sent: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        sent.append(request)
        return httpx2.Response(status, json=body)

    client = OpenRouter("test-key", MODEL, transport=httpx2.MockTransport(handler))
    result = client.structured("rules", "data", schema(assistant.Proposal), max_tokens=2_000)
    return result, sent[0]


def test_one_request_and_its_answer() -> None:
    (found, usage), request = call(reply())
    assert found == GOOD
    assert str(request.url) == URL and request.headers["authorization"] == "Bearer test-key"
    body = json.loads(request.content)
    assert body["model"] == MODEL and body["max_tokens"] == 2_000
    assert [m["role"] for m in body["messages"]] == ["system", "user"]
    assert body["response_format"]["json_schema"]["strict"] is True
    assert body["provider"] == {
        "require_parameters": True,
        "data_collection": "deny",
        "max_price": {"prompt": 0.1, "completion": 0.5},
    }
    assert (usage.tokens_in, usage.tokens_out, usage.cost_usd) == (3_000, 400, Decimal("0.0006"))


def test_the_cost_is_worked_out_when_openrouter_does_not_say_it() -> None:
    (_, usage), _ = call(reply(usage={"prompt_tokens": 3_000, "completion_tokens": 400}))
    assert usage.cost_usd == Decimal("0.0005") and usage.known


@pytest.mark.parametrize(
    ("body", "code"),
    [
        (reply(stop="length"), "rewrite_cut_short"),
        (reply(stop="content_filter"), "rewrite_refused"),
        (reply(stop="tool_calls"), "rewrite_incomplete"),
        (reply("not json"), "rewrite_invalid"),
        (reply(None), "rewrite_invalid"),
        ({"error": {"code": 502, "message": "x"}}, "provider_error"),
        (reply(choices=[]), "provider_error"),
    ],
)
def test_failures_inside_a_200_reply(body: dict[str, Any], code: str) -> None:
    with pytest.raises(ProviderError) as failure:
        call(body)
    assert failure.value.code == code


@pytest.mark.parametrize(
    ("status", "code"),
    [
        (401, "provider_access_denied"),
        (402, "provider_quota"),
        (429, "provider_rate_limit"),
        (400, "provider_refused_request"),
        (503, "provider_error"),
    ],
)
def test_failures_by_status(status: int, code: str) -> None:
    with pytest.raises(ProviderError) as failure:
        call({"error": {"code": status, "message": "x"}}, status)
    assert failure.value.code == code


def test_a_message_in_a_wrong_shape_is_a_failure() -> None:
    with pytest.raises(ProviderError) as failure:
        call(reply(choices=[{"finish_reason": "stop", "message": "x"}]))
    assert failure.value.code == "rewrite_invalid"


def test_the_links_keep_the_names_of_the_screens() -> None:
    assert assistant.LINKS["blog_writer"] == ("Blog Writer", "/blog-writer")


def test_a_model_without_a_price_is_refused() -> None:
    with pytest.raises(ProviderError):
        OpenRouter("test-key", "some/model")


def test_the_assistant_uses_only_the_openrouter_key() -> None:
    def settings(**keys: Any) -> Settings:
        return Settings(_env_file=None, **keys)

    assert assistant.get_writer(settings(openrouter_api_key="", anthropic_api_key="a")) is None
    old = settings(openrouter_api_key="b", assistant_model="claude-haiku-5-5")
    assert assistant.get_writer(old) is None  # The value before D-143: off, not an error.
    writer = assistant.get_writer(settings(openrouter_api_key="b", assistant_model=MODEL))
    assert isinstance(writer, OpenRouter)
    assert assistant.highest_cost(writer) > 0
