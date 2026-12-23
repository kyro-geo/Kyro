"""Contract tests of the DataForSEO and Serper adapters against their documented formats. They
call nothing: every reply comes from a mock transport (D-094, CLAUDE.md Section 13)."""

import base64
import json
from collections.abc import Callable
from decimal import Decimal
from typing import Any

import httpx2
import pytest
from keyword_samples import ranked_item, ranked_reply, serper_reply
from kyro_api.keywords.providers import (
    DATAFORSEO_URL,
    SERPER_URL,
    DataForSEO,
    Serper,
    dataforseo_highest_cost,
)
from kyro_api.measure.provider import ProviderError
from kyro_api.settings import Settings

Reply = dict[str, Any] | Callable[[httpx2.Request], httpx2.Response]


def transport(reply: Reply, status: int = 200) -> tuple[httpx2.MockTransport, list[httpx2.Request]]:
    requests: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return reply(request) if callable(reply) else httpx2.Response(status, json=reply)

    return httpx2.MockTransport(handler), requests


def dataforseo(reply: Reply, status: int = 200) -> tuple[DataForSEO, list[httpx2.Request]]:
    mock, requests = transport(reply, status)
    return DataForSEO("login@example.test", "not-a-password", rows=50, transport=mock), requests


def serper(reply: Reply, status: int = 200) -> tuple[Serper, list[httpx2.Request]]:
    mock, requests = transport(reply, status)
    return Serper("not-a-key", usd_per_credit=Decimal("0.001"), transport=mock), requests


def error_of(call: Callable[[], object]) -> ProviderError:
    with pytest.raises(ProviderError) as caught:
        call()
    return caught.value


def test_both_providers_are_off_unless_the_team_turns_them_on() -> None:
    settings = Settings(_env_file=None)
    assert settings.dataforseo_enabled is False
    assert settings.serper_enabled is False


# DataForSEO ---------------------------------------------------------------------------------


def test_the_dataforseo_request_follows_the_documentation() -> None:
    provider, requests = dataforseo(ranked_reply())
    provider.ranked_keywords("rival.example", country="Pakistan")
    (request,) = requests
    assert str(request.url) == DATAFORSEO_URL
    login = base64.b64decode(request.headers["Authorization"].removeprefix("Basic ")).decode()
    assert login == "login@example.test:not-a-password"
    (task,) = json.loads(request.content)  # A JSON array of one task.
    assert task == {
        "target": "rival.example", "location_name": "Pakistan", "language_code": "en",
        "item_types": ["organic"], "limit": 50,
        "order_by": ["ranked_serp_element.serp_item.rank_group,asc"],
    }  # fmt: skip


def test_dataforseo_items_become_ranked_keywords_with_their_cost() -> None:
    provider, _ = dataforseo(ranked_reply())
    ranked = provider.ranked_keywords("rival.example", country="Pakistan")
    assert [(k.keyword, k.volume, k.intent, k.position) for k in ranked.keywords] == [
        ("tax consultant lahore", 1900, "commercial", 3),
        ("ntn registration", 5400, "informational", 7),
        ("accountant near me", None, "local", 12),
    ]
    assert ranked.keywords[0].url == "https://rival.example/tax"
    assert ranked.usage.cost_usd == Decimal("0.01236")
    assert ranked.usage.known is True


def test_unusable_items_are_left_out_never_guessed() -> None:
    bad = [
        ranked_item("", 10, "commercial", 2, "https://rival.example/"),
        ranked_item("no position", 10, "commercial", 0, "https://rival.example/"),
        ranked_item("odd intent", -5, "spam", 4, "javascript:alert(1)"),
    ]
    provider, _ = dataforseo(ranked_reply(bad))
    ranked = provider.ranked_keywords("rival.example", country="Pakistan")
    assert [(k.keyword, k.volume, k.intent, k.url) for k in ranked.keywords] == [
        ("odd intent", None, None, None)
    ]


def test_a_reply_without_its_cost_counts_the_highest_cost() -> None:
    provider, _ = dataforseo(ranked_reply(cost=None))
    usage = provider.ranked_keywords("rival.example", country="Pakistan").usage
    assert usage.known is False
    assert usage.cost_usd == dataforseo_highest_cost(50) == Decimal("0.018")


@pytest.mark.parametrize(("code", "expected", "retry"), [
    (40501, "provider_refused_request", False),
    (50000, "provider_error", True),
])  # fmt: skip
def test_dataforseo_codes_in_the_body_are_errors(code: int, expected: str, retry: bool) -> None:
    reply = ranked_reply()
    reply["tasks"][0]["status_code"] = code
    provider, _ = dataforseo(reply)
    error = error_of(lambda: provider.ranked_keywords("rival.example", country="Pakistan"))
    assert (error.code, error.retry) == (expected, retry)
    assert error.usage is not None  # A refused task may still be billed: its cost is logged.


def test_dataforseo_http_errors() -> None:
    provider, _ = dataforseo({"status_code": 40100}, status=401)
    assert error_of(lambda: provider.ranked_keywords("x.example", country="Pakistan")).code == (
        "provider_access_denied"
    )


# Serper -------------------------------------------------------------------------------------


def test_the_serper_request_follows_the_contract() -> None:
    provider, requests = serper(serper_reply())
    provider.top_ten("tax consultant lahore", country="PK")
    (request,) = requests
    assert str(request.url) == SERPER_URL
    assert request.headers["X-API-KEY"] == "not-a-key"
    assert json.loads(request.content) == {
        "q": "tax consultant lahore", "gl": "pk", "hl": "en", "num": 10,
    }  # fmt: skip


def test_serper_results_become_domains_in_order_with_their_cost() -> None:
    provider, _ = serper(serper_reply())
    top = provider.top_ten("tax consultant lahore", country="PK")
    assert top.domains == ["rival.example", "directory.example", "shop.example.com"]
    assert top.usage.cost_usd == Decimal("0.001")


def test_serper_without_organic_results_is_an_error_not_an_empty_top_ten() -> None:
    provider, _ = serper({"credits": 1})
    error = error_of(lambda: provider.top_ten("q", country="PK"))
    assert error.code == "provider_bad_answer"


def test_serper_without_credits_counts_the_highest_cost() -> None:
    provider, _ = serper(serper_reply(credits=None))
    usage = provider.top_ten("q", country="PK").usage
    assert (usage.known, usage.cost_usd) == (False, Decimal("0.002"))
