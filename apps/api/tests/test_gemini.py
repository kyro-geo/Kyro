"""Contract test of the Gemini adapter against the documented format. Calls nothing (D-041)."""

import json
from collections.abc import Callable
from decimal import Decimal
from typing import Any

import httpx2
import pytest
from gemini_samples import SUPPORTED, TEXT, answer
from kyro_api.measure.engines import Market
from kyro_api.measure.gemini import URL, Gemini, highest_cost, place_of
from kyro_api.measure.provider import ProviderError

Reply = dict[str, Any] | Callable[[httpx2.Request], httpx2.Response]


def engine(reply: Reply, status: int = 200) -> tuple[Gemini, list[httpx2.Request]]:
    requests: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return reply(request) if callable(reply) else httpx2.Response(status, json=reply)

    api = Gemini("test-key", "gemini-3.5-flash-lite", transport=httpx2.MockTransport(handler))
    return api, requests


def error_of(call: Callable[[], object]) -> ProviderError:
    with pytest.raises(ProviderError) as caught:
        call()
    return caught.value


def test_the_request_follows_the_documentation() -> None:
    gemini, requests = engine(answer())
    gemini.ask("best accountants in Lahore", Market("PK", "Lahore"))
    (request,) = requests
    assert str(request.url) == URL
    assert request.headers["x-goog-api-key"] == "test-key"
    assert request.headers["api-revision"] == "2026-05-20"
    body = json.loads(request.content)
    assert body["model"] == "gemini-3.5-flash-lite"
    assert body["input"] == "best accountants in Lahore"
    assert body["tools"] == [{"type": "google_search"}]
    assert body["store"] is False
    assert body["generation_config"]["max_output_tokens"] == 4_000
    assert body["system_instruction"] == (
        "The person asking is in Lahore, Pakistan. Answer for someone there."
    )
    gemini.ask("best accountants", Market())
    assert "system_instruction" not in json.loads(requests[1].content)


def test_the_place_is_said_in_words() -> None:
    assert place_of(Market("AE", None)) == "The person asking is in AE. Answer for someone there."
    assert place_of(Market(None, "Karachi")) is not None
    assert place_of(Market()) is None


def test_the_answer_its_sources_suggestions_and_cost() -> None:
    gemini, _ = engine(answer(model="gemini-3.5-flash-lite-001"))
    result = gemini.ask("q", Market())
    assert result.text == TEXT
    assert result.names_text == TEXT  # The note marks a sentence, not a link: nothing is removed.
    assert [(c.url, c.title, c.domain) for c in result.citations] == [
        ("https://rival.example/list", "Best firms", "rival.example")
    ]
    assert result.search_suggestions is not None and "chip" in result.search_suggestions
    usage = result.usage
    assert usage.model_id == "gemini-3.5-flash-lite-001"
    assert (usage.tokens_in, usage.tokens_out, usage.searches) == (4_000, 250, 2)
    # 2 searches at $0.014, 4,000 input at $0.30 and 250 output at $2.50 per million.
    assert usage.cost_usd == Decimal("0.028") + Decimal("0.0012") + Decimal("0.000625")
    assert usage.cost_usd < gemini.highest_cost


def test_positions_in_bytes_become_positions_in_characters() -> None:
    from kyro_api.measure.gemini import output_text

    text, notes = output_text(answer())
    (note,) = notes
    assert text[note["start_index"] : note["end_index"]] == SUPPORTED


def test_every_search_the_model_ran_is_paid_for() -> None:
    reply = answer()
    reply["usage"].pop("grounding_tool_count")
    gemini, _ = engine(reply)
    assert gemini.ask("q", Market()).usage.searches == 2  # The two queries of the one call.


def test_an_answer_without_a_search_is_asked_again() -> None:
    reply = answer()
    reply["steps"] = [step for step in reply["steps"] if step["type"] == "model_output"]
    gemini, _ = engine(reply)
    error = error_of(lambda: gemini.ask("q", Market()))
    assert (error.code, error.retry) == ("answer_without_search", True)
    assert error.usage is not None


@pytest.mark.parametrize(
    ("status", "code", "retry"),
    [("incomplete", "answer_incomplete", False), ("failed", "answer_failed", True)],
)
def test_an_unfinished_answer_is_never_scored(status: str, code: str, retry: bool) -> None:
    gemini, _ = engine(answer(status=status))
    error = error_of(lambda: gemini.ask("q", Market()))
    assert (error.code, error.retry) == (code, retry)


def test_an_empty_answer_is_an_error() -> None:
    gemini, _ = engine(answer(text="  "))
    assert error_of(lambda: gemini.ask("q", Market())).code == "answer_empty"


@pytest.mark.parametrize(
    ("status", "code", "retry"),
    [
        (400, "provider_refused_request", False),
        (403, "provider_access_denied", False),
        (429, "provider_rate_limit", True),
        (500, "provider_error", True),
        (503, "provider_error", True),
    ],
)
def test_http_errors(status: int, code: str, retry: bool) -> None:
    body = {"error": {"code": status, "status": "RESOURCE_EXHAUSTED", "message": "x"}}
    gemini, _ = engine(body, status)
    error = error_of(lambda: gemini.ask("q", Market()))
    assert (error.code, error.retry) == (code, retry)


def test_a_model_without_a_price_cannot_be_used() -> None:
    with pytest.raises(ProviderError, match="unknown_model_price"):
        Gemini("k", "gemini-unknown")
    assert highest_cost("gemini-3.5-flash-lite") == Decimal("0.14") + Decimal("0.03") + Decimal(
        "0.01"
    )


def test_a_google_redirect_is_shown_with_the_real_domain() -> None:
    reply = answer()
    note = reply["steps"][2]["content"][0]["annotations"][0]
    note["url"] = "https://vertexaisearch.cloud.google.com/grounding-api-redirect/abc"
    note["title"] = "rival.example"
    gemini, requests = engine(reply)
    (citation,) = gemini.ask("q", Market()).citations
    assert citation.domain == "rival.example"
    assert len(requests) == 1  # The redirect itself is never opened.
