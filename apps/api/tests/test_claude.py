"""Contract test of the Claude adapter against the documented format. Calls nothing (D-043)."""

import json
from collections.abc import Callable
from decimal import Decimal
from typing import Any

import httpx2
import pytest
from claude_samples import answer
from kyro_api.measure.claude import URL, Claude
from kyro_api.measure.engines import Market
from kyro_api.measure.provider import ProviderError

Reply = dict[str, Any] | Callable[[httpx2.Request], httpx2.Response]


def engine(reply: Reply, status: int = 200) -> tuple[Claude, list[httpx2.Request]]:
    requests: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return reply(request) if callable(reply) else httpx2.Response(status, json=reply)

    return Claude("test-key", "claude-haiku-5-5", transport=httpx2.MockTransport(handler)), requests


def error_of(call: Callable[[], object]) -> ProviderError:
    with pytest.raises(ProviderError) as caught:
        call()
    return caught.value


def test_the_request_follows_the_documentation() -> None:
    claude, requests = engine(answer())
    claude.ask("best accountants in Lahore", Market("PK", "Lahore"))
    (request,) = requests
    assert str(request.url) == URL
    assert request.headers["x-api-key"] == "test-key"
    assert request.headers["anthropic-version"] == "2023-06-01"
    body = json.loads(request.content)
    assert body["model"] == "claude-haiku-5-5"
    assert body["messages"] == [{"role": "user", "content": "best accountants in Lahore"}]
    assert body["tools"] == [
        {
            "type": "web_search_20250305",
            "name": "web_search",
            "max_uses": 3,
            "user_location": {"type": "approximate", "country": "PK", "city": "Lahore"},
        }
    ]
    assert "temperature" not in body and "thinking" not in body
    claude.ask("best accountants", Market())
    assert "user_location" not in json.loads(requests[1].content)["tools"][0]


def test_a_country_that_the_search_tool_refuses_is_left_out() -> None:
    def reply(request: httpx2.Request) -> httpx2.Response:
        place = json.loads(request.content)["tools"][0].get("user_location", {})
        if place.get("country") == "PK":
            return httpx2.Response(400, json={"error": {"type": "invalid_request_error"}})
        return httpx2.Response(200, json=answer())

    requests: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return reply(request)

    claude = Claude("test-key", "claude-haiku-5-5", transport=httpx2.MockTransport(handler))
    for _ in range(2):
        assert claude.ask("best accountants", Market("PK", "Lahore")).text
    places = [json.loads(r.content)["tools"][0]["user_location"] for r in requests]
    city = {"type": "approximate", "city": "Lahore"}
    # Refused once, then remembered.
    assert places == [{"type": "approximate", "country": "PK", "city": "Lahore"}, city, city]


def test_another_refusal_is_still_an_error() -> None:
    claude, requests = engine({"error": {"type": "invalid_request_error"}}, 400)
    for _ in range(2):  # The country was not the reason, so it is sent again the next time.
        assert error_of(lambda: claude.ask("q", Market("PK"))).code == "provider_refused_request"
    assert len(requests) == 4
    assert "user_location" in json.loads(requests[2].content)["tools"][0]


def test_the_answer_its_sources_and_its_cost() -> None:
    claude, _ = engine(answer(model="claude-haiku-5-5"))
    result = claude.ask("q", Market())
    assert result.text == (
        "Two firms stand out. Rival Accounting is the largest. Example Books also helps."
    )
    assert result.names_text == result.text
    assert [(c.url, c.title, c.domain) for c in result.citations] == [
        ("https://rival.example/list", "Best firms", "rival.example")
    ]
    usage = result.usage
    assert (usage.tokens_in, usage.tokens_out, usage.searches) == (5_000, 400, 1)
    # 1 search at $0.01, 5,000 input at $0.10 and 400 output at $0.50 per million.
    assert usage.cost_usd == Decimal("0.01") + Decimal("0.0005") + Decimal("0.0002")
    assert usage.cost_usd < claude.highest_cost


def test_a_long_prompt_pays_the_higher_price() -> None:
    reply = answer()
    reply["usage"]["input_tokens"] = 120_000
    claude, _ = engine(reply)
    usage = claude.ask("q", Market()).usage
    assert usage.cost_usd == Decimal("0.01") + Decimal("0.06") + Decimal("0.001")
    assert usage.cost_usd < claude.highest_cost


def test_a_search_that_failed_is_not_a_search() -> None:
    reply = answer()
    reply["content"][2]["content"] = {
        "type": "web_search_tool_result_error",
        "error_code": "unavailable",
    }
    claude, _ = engine(reply)
    error = error_of(lambda: claude.ask("q", Market()))
    assert (error.code, error.retry) == ("answer_without_search", True)


@pytest.mark.parametrize(
    ("reason", "code", "retry"),
    [
        ("refusal", "answer_refused", False),
        ("max_tokens", "answer_cut_short", False),
        ("pause_turn", "answer_incomplete", True),
        ("tool_use", "answer_incomplete", False),
    ],
)
def test_an_unfinished_answer_is_never_scored(reason: str, code: str, retry: bool) -> None:
    claude, _ = engine(answer(stop_reason=reason))
    error = error_of(lambda: claude.ask("q", Market()))
    assert (error.code, error.retry) == (code, retry)
    assert error.usage is not None


def test_an_empty_answer_is_an_error() -> None:
    reply = answer()
    reply["content"] = [block for block in reply["content"] if block["type"] != "text"]
    claude, _ = engine(reply)
    assert error_of(lambda: claude.ask("q", Market())).code == "answer_empty"


@pytest.mark.parametrize(
    ("status", "code", "retry", "billed"),
    [
        (400, "provider_refused_request", False, False),
        (401, "provider_access_denied", False, False),
        (429, "provider_rate_limit", True, False),
        (500, "provider_error", True, True),
        (529, "provider_error", True, False),  # Overloaded: nothing was made.
    ],
)
def test_http_errors(status: int, code: str, retry: bool, billed: bool) -> None:
    body = {"type": "error", "error": {"type": "overloaded_error", "message": "x"}}
    claude, _ = engine(body, status)
    error = error_of(lambda: claude.ask("q", Market()))
    assert (error.code, error.retry, error.maybe_billed) == (code, retry, billed)


def test_a_model_without_a_price_cannot_be_used() -> None:
    with pytest.raises(ProviderError, match="unknown_model_price"):
        Claude("k", "claude-unknown")
