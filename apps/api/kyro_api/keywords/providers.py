"""Keyword data providers: DataForSEO Labs (keywords a domain ranks for, with volume and intent)
and Serper (Google's top 10 for one query). FR-3.6, FR-3.7, FR-2.10, SI-8, D-094.

Both are paid and not yet approved by the team (Q-023), so both are off unless a flag and a key are
set (`Settings.dataforseo_enabled`, `Settings.serper_enabled`). Their numbers are estimates and the
screen labels them so (BR-42). Each adapter only builds its request and reads its reply; the caller
runs it through the spend guard, which logs the cost in `llm_calls` (non-negotiable 8).

Contracts, read on 23 December 2026:
- DataForSEO: POST https://api.dataforseo.com/v3/dataforseo_labs/google/ranked_keywords/live,
  HTTP Basic auth with the API login and password, a JSON array of one task. The reply carries
  `status_code` 20000 on success, for the request and for each task, and `cost` in US dollars.
  Items: `keyword_data.keyword`, `keyword_data.keyword_info.search_volume`,
  `keyword_data.search_intent_info.main_intent`, `ranked_serp_element.serp_item.rank_group` and
  `.url`. Price: $0.012 a task plus $0.00012 a row (Live mode).
- Serper: POST https://google.serper.dev/search with the `X-API-KEY` header and `q`, `gl`, `hl`,
  `num`. The reply has `organic` results with `position` and `link`, and `credits`. Serper's API
  documentation could not be reached on that date; this contract comes from serper.dev's own
  sample replies and widely used client libraries, and must be checked in Serper's playground
  before the flag is turned on (Q-023).
"""

import base64
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Literal
from urllib.parse import urlsplit

import httpx2

from kyro_api.measure.provider import CircuitBreaker, JsonApi, ProviderError, Usage

DATAFORSEO_URL = "https://api.dataforseo.com/v3/dataforseo_labs/google/ranked_keywords/live"
DATAFORSEO_MODEL = "dataforseo_labs/google/ranked_keywords/live"
DATAFORSEO_TASK_USD = Decimal("0.012")
DATAFORSEO_ROW_USD = Decimal("0.00012")
SERPER_URL = "https://google.serper.dev/search"
SERPER_MODEL = "serper/search"
SERPER_MOST_CREDITS = 2  # A reply that does not say what it used counts as two credits.

Intent = Literal["informational", "commercial", "local", "transactional", "navigational"]
_INTENTS: frozenset[str] = frozenset(
    ("informational", "commercial", "local", "transactional", "navigational")
)


@dataclass(frozen=True)
class RankedKeyword:
    keyword: str
    volume: int | None  # Monthly searches, an estimate; None when the provider has none.
    intent: Intent | None
    position: int  # Google position of the domain for the keyword.
    url: str | None  # The domain's page that ranks.


@dataclass(frozen=True)
class Ranked:
    keywords: list[RankedKeyword]
    usage: Usage


@dataclass(frozen=True)
class TopTen:
    domains: list[str]  # In order, without "www.", position 1 first.
    urls: list[str]
    usage: Usage


def _domain(url: str) -> str:
    return (urlsplit(url).hostname or "").lower().removeprefix("www.")


def dataforseo_highest_cost(rows: int) -> Decimal:
    return DATAFORSEO_TASK_USD + DATAFORSEO_ROW_USD * rows


class DataForSEO:
    provider = "dataforseo"
    model = DATAFORSEO_MODEL

    def __init__(
        self,
        login: str,
        password: str,
        *,
        rows: int = 100,
        transport: httpx2.BaseTransport | None = None,
        breaker: CircuitBreaker | None = None,
    ) -> None:
        token = base64.b64encode(f"{login}:{password}".encode()).decode()
        self.rows = rows
        self._api = JsonApi(
            DATAFORSEO_URL, {"Authorization": f"Basic {token}"}, transport=transport,
            breaker=breaker,
        )  # fmt: skip

    @property
    def highest_cost(self) -> Decimal:
        return dataforseo_highest_cost(self.rows)

    def ranked_keywords(self, domain: str, *, country: str, language: str = "en") -> Ranked:
        """Organic Google keywords of `domain` in `country` (a full English name, as DataForSEO's
        `location_name` takes it), best positions first."""
        raw = self._api.post(
            [
                {
                    "target": domain,
                    "location_name": country,
                    "language_code": language,
                    "item_types": ["organic"],
                    "limit": self.rows,
                    "order_by": ["ranked_serp_element.serp_item.rank_group,asc"],
                }
            ]
        )
        cost = _money(raw.get("cost"))
        usage = Usage(self.model, cost_usd=cost if cost is not None else self.highest_cost,
                      known=cost is not None)  # fmt: skip
        if raw.get("status_code") != 20000:
            raise _dataforseo_error(raw.get("status_code"), usage)
        tasks = raw.get("tasks") or []
        task = tasks[0] if tasks and isinstance(tasks[0], dict) else {}
        if task.get("status_code") != 20000:
            raise _dataforseo_error(task.get("status_code"), usage)
        results = task.get("result") or []
        items = (results[0] or {}).get("items") or [] if results else []
        return Ranked([k for item in items if (k := _ranked(item))], usage)


def _money(value: Any) -> Decimal | None:
    if isinstance(value, bool) or not isinstance(value, int | float | str):
        return None
    try:
        amount = Decimal(str(value))
    except ArithmeticError:
        return None
    return amount if amount >= 0 else None


def _dataforseo_error(code: Any, usage: Usage) -> ProviderError:
    """DataForSEO answers HTTP 200 and puts its own five-digit code in the body. Only the classes
    are relied on here (5xxxx: its side, so try again; 4xxxx: the request or the account), because
    the full list was not checked; the stored code says which class it was."""
    number = code if isinstance(code, int) and not isinstance(code, bool) else 0
    if number >= 50000:
        return ProviderError("provider_error", retry=True, usage=usage)
    return ProviderError("provider_refused_request", usage=usage)


def _ranked(item: Any) -> RankedKeyword | None:
    if not isinstance(item, dict):
        return None
    data = item.get("keyword_data") or {}
    serp = (item.get("ranked_serp_element") or {}).get("serp_item") or {}
    keyword = data.get("keyword")
    position = serp.get("rank_group")
    if not isinstance(keyword, str) or not keyword.strip():
        return None
    if isinstance(position, bool) or not isinstance(position, int) or position < 1:
        return None
    volume = (data.get("keyword_info") or {}).get("search_volume")
    intent = (data.get("search_intent_info") or {}).get("main_intent")
    url = serp.get("url")
    return RankedKeyword(
        keyword=" ".join(keyword.split())[:200],
        volume=volume if isinstance(volume, int) and not isinstance(volume, bool)
        and volume >= 0 else None,
        intent=intent if intent in _INTENTS else None,
        position=position,
        url=url if isinstance(url, str) and url.startswith(("https://", "http://")) else None,
    )  # fmt: skip


class Serper:
    provider = "serper"
    model = SERPER_MODEL

    def __init__(
        self,
        api_key: str,
        *,
        usd_per_credit: Decimal,
        transport: httpx2.BaseTransport | None = None,
        breaker: CircuitBreaker | None = None,
    ) -> None:
        self._usd = usd_per_credit
        self._api = JsonApi(
            SERPER_URL, {"X-API-KEY": api_key}, transport=transport, breaker=breaker
        )

    @property
    def highest_cost(self) -> Decimal:
        return self._usd * SERPER_MOST_CREDITS

    def top_ten(self, query: str, *, country: str, language: str = "en") -> TopTen:
        """Google's organic top 10 for `query` in `country` (an ISO 3166 two-letter code)."""
        raw = self._api.post({"q": query, "gl": country.lower(), "hl": language, "num": 10})
        credits = raw.get("credits")
        known = isinstance(credits, int) and not isinstance(credits, bool) and credits >= 0
        used = credits if isinstance(credits, int) and known else SERPER_MOST_CREDITS
        usage = Usage(self.model, searches=1, cost_usd=self._usd * used, known=known)
        organic = raw.get("organic")
        if not isinstance(organic, list):
            raise ProviderError("provider_bad_answer", retry=True, usage=usage)
        results = sorted(
            (
                (r["position"], r["link"])
                for r in organic
                if isinstance(r, dict) and isinstance(r.get("position"), int)
                and isinstance(r.get("link"), str) and r["link"].startswith(("https://", "http://"))
            ),
            key=lambda pair: pair[0],
        )[:10]  # fmt: skip
        urls = [link for _, link in results]
        return TopTen([_domain(url) for url in urls], urls, usage)
