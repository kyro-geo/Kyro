"""Contract test of the Perplexity adapter against the documented format. Calls nothing (D-042)."""

import json
from collections.abc import Callable
from decimal import Decimal
from typing import Any

import httpx2
import pytest
from kyro_api.measure.engines import Market
from kyro_api.measure.perplexity import URL, Perplexity
from kyro_api.measure.provider import ProviderError
from perplexity_samples import TEXT, answer

MODEL = "perplexity/sonar"
FAKE_KEY = "test-key"
Reply = dict[str, Any] | Callable[[httpx2.Request], httpx2.Response]


def engine(reply: Reply, status: int = 200) -> tuple[Perplexity, list[httpx2.Request]]:
    requests: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return reply(request) if callable(reply) else httpx2.Response(status, json=reply)

    adapter = Perplexity(FAKE_KEY, MODEL, transport=httpx2.MockTransport(handler))
    return adapter, requests


def error_of(call: Callable[[], object]) -> ProviderError:
    with pytest.raises(ProviderError) as caught:
        call()
    return caught.value


def test_the_request_follows_the_documentation() -> None:
    perplexity, requests = engine(answer())
    perplexity.ask("best accountants in Lahore", Market("PK", "Lahore"))
    (request,) = requests
    assert str(request.url) == URL
    assert request.headers["authorization"] == "Bearer test-key"
    body = json.loads(request.content)
    assert body["model"] == "perplexity/sonar"  # "sonar" alone is refused by the Agent API.
    assert body["input"] == "best accountants in Lahore"
    assert body["max_output_tokens"] == 4_000
    assert body["tools"] == [
        {
            "type": "web_search",
            "search_type": "web",
            "user_location": {"country": "PK", "city": "Lahore"},
        }
    ]
    perplexity.ask("best accountants", Market())
    assert "user_location" not in json.loads(requests[1].content)["tools"][0]


def test_the_answer_its_sources_and_its_cost() -> None:
    perplexity, _ = engine(answer())
    result = perplexity.ask("q", Market())
    assert result.text == TEXT
    assert "[1]" not in result.names_text and "Rival Accounting" in result.names_text
    # Only the results the answer points to, in the order it first does.
    assert [(c.url, c.title, c.domain) for c in result.citations] == [
        ("https://rival.example/list", "Best firms", "rival.example"),
        ("https://www.third.example/", "Third", "third.example"),
    ]
    usage = result.usage
    assert (usage.model_id, usage.tokens_in, usage.tokens_out, usage.searches) == (
        "perplexity/sonar", 2_000, 300, 1,
    )  # fmt: skip
    assert usage.cost_usd == Decimal("0.00375")  # As Perplexity states it.
    assert usage.cost_usd < perplexity.highest_cost


def test_without_a_stated_cost_the_price_list_is_used() -> None:
    reply = answer()
    reply["usage"].pop("cost")
    perplexity, _ = engine(reply)
    # 1 search at $0.0025, 2,000 input at $0.25 and 300 output at $2.50 per million.
    assert perplexity.ask("q", Market()).usage.cost_usd == Decimal("0.00375")


def test_an_answer_without_markers_keeps_every_source() -> None:
    perplexity, _ = engine(answer(text="Example Books is recommended."))
    assert len(perplexity.ask("q", Market()).citations) == 3


def test_an_answer_without_a_search_is_asked_again() -> None:
    reply = answer()
    reply["output"] = [item for item in reply["output"] if item["type"] == "message"]
    perplexity, _ = engine(reply)
    error = error_of(lambda: perplexity.ask("q", Market()))
    assert (error.code, error.retry) == ("answer_without_search", True)


@pytest.mark.parametrize(
    ("status", "retry"), [("incomplete", False), ("failed", True), ("in_progress", False)]
)
def test_an_unfinished_answer_is_never_scored(status: str, retry: bool) -> None:
    perplexity, _ = engine(answer(status=status))
    error = error_of(lambda: perplexity.ask("q", Market()))
    assert (error.code, error.retry) == ("answer_incomplete", retry)


def test_an_empty_answer_is_an_error() -> None:
    perplexity, _ = engine(answer(text=" "))
    assert error_of(lambda: perplexity.ask("q", Market())).code == "answer_empty"


@pytest.mark.parametrize(
    ("status", "body", "code", "retry"),
    [
        (400, {}, "provider_refused_request", False),
        (401, {}, "provider_access_denied", False),
        (429, {}, "provider_rate_limit", True),
        (429, {"error": {"code": "insufficient_quota"}}, "provider_quota", False),
        (502, {}, "provider_error", True),
    ],
)
def test_http_errors(status: int, body: dict[str, Any], code: str, retry: bool) -> None:
    perplexity, _ = engine(body, status)
    error = error_of(lambda: perplexity.ask("q", Market()))
    assert (error.code, error.retry) == (code, retry)


def test_a_model_without_a_price_cannot_be_used() -> None:
    with pytest.raises(ProviderError, match="unknown_model_price"):
        Perplexity("k", "sonar")
