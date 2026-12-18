"""Google's read-only data APIs: which GA4 properties and Search Console sites the consent reaches.

Formats follow Google's documentation as read on 18 December 2026 (D-052):
- GA4 Admin API `GET analyticsadmin.googleapis.com/v1beta/accountSummaries`: pages of at most 200,
  each summary with `propertySummaries[]` of `property` ("properties/123") and `displayName`.
- Search Console `GET www.googleapis.com/webmasters/v3/sites`: `siteEntry[]` of `siteUrl` and
  `permissionLevel`. Unverified sites have no data, so they are not offered.
"""

from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

import httpx2

from kyro_api.google.oauth import GoogleError, client, reply_json, send, status_error

ACCOUNT_SUMMARIES_URL = "https://analyticsadmin.googleapis.com/v1beta/accountSummaries"
SITES_URL = "https://www.googleapis.com/webmasters/v3/sites"
MOST_PAGES = 20  # 4,000 properties: far beyond any customer; stops a reply that never ends.
READABLE_SITES = ("siteOwner", "siteFullUser", "siteRestrictedUser")


@dataclass(frozen=True)
class Property:
    id: str  # "properties/123", or a Search Console siteUrl.
    name: str
    account: str | None = None


class GoogleData:
    def __init__(self, *, transport: httpx2.BaseTransport | None = None) -> None:
        self.http = client(transport)

    def _get(self, url: str, access_token: str, params: dict[str, Any]) -> dict[str, Any]:
        headers = {"Authorization": f"Bearer {access_token}"}
        response = send(self.http, "GET", url, params=params, headers=headers)
        if response.status_code != 200:
            raise status_error(response)
        return reply_json(response)

    def ga4_properties(self, access_token: str) -> list[Property]:
        found: list[Property] = []
        token: str | None = None
        for _ in range(MOST_PAGES):
            params: dict[str, Any] = {"pageSize": 200}
            if token:
                params["pageToken"] = token
            body = self._get(ACCOUNT_SUMMARIES_URL, access_token, params)
            for account in _list(body, "accountSummaries"):
                account_name = _text(account.get("displayName"))
                for summary in _list(account, "propertySummaries"):
                    property_id = _text(summary.get("property"))
                    if property_id.startswith("properties/") and property_id[11:].isdigit():
                        name = _text(summary.get("displayName")) or property_id
                        found.append(Property(property_id, name, account_name or None))
            token = _text(body.get("nextPageToken")) or None
            if token is None:
                return found
        raise GoogleError("google_too_many_properties")

    def gsc_sites(self, access_token: str) -> list[Property]:
        body = self._get(SITES_URL, access_token, {})
        sites = []
        for entry in _list(body, "siteEntry"):
            url = _text(entry.get("siteUrl"))
            if url and entry.get("permissionLevel") in READABLE_SITES and len(url) <= 500:
                sites.append(Property(url, url.removeprefix("sc-domain:")))
        return sites


def _list(body: dict[str, Any], key: str) -> list[dict[str, Any]]:
    value = body.get(key)
    return [item for item in value if isinstance(item, dict)] if isinstance(value, list) else []


def _text(value: Any) -> str:
    return value[:500] if isinstance(value, str) else ""


# Reports ----------------------------------------------------------------------------------------
# GA4 Data API `POST analyticsdata.googleapis.com/v1beta/{property}:runReport`: rows of
# `dimensionValues[].value` and `metricValues[].value` (strings); dates as YYYYMMDD; pages by
# `limit` and `offset`, with `rowCount` for the whole result.
# Search Console `POST .../sites/{siteUrl}/searchAnalytics/query`: rows of `keys[]`, `clicks`,
# `impressions` and `position`; dates as YYYY-MM-DD in Pacific time; pages of at most 25,000 by
# `startRow`. Days without data are left out by both.

RUN_REPORT_URL = "https://analyticsdata.googleapis.com/v1beta/{property}:runReport"
SEARCH_ANALYTICS_URL = "https://www.googleapis.com/webmasters/v3/sites/{site}/searchAnalytics/query"
GA4_PAGE = 50_000
GSC_PAGE = 25_000


class TooManyRowsError(GoogleError):
    def __init__(self) -> None:
        super().__init__("google_too_many_rows")


def _post(http: httpx2.Client, url: str, access_token: str, body: dict[str, Any]) -> dict[str, Any]:
    headers = {"Authorization": f"Bearer {access_token}"}
    response = send(http, "POST", url, json=body, headers=headers)
    if response.status_code != 200:
        raise status_error(response)
    return reply_json(response)


def ga4_report(
    data: GoogleData,
    access_token: str,
    property_id: str,
    start: str,
    end: str,
    dimensions: list[str],
    *,
    most_rows: int,
) -> list[tuple[list[str], int]]:
    """Rows of dimension values and sessions."""
    if not (property_id.startswith("properties/") and property_id[11:].isdigit()):
        raise GoogleError("google_property_invalid")
    url = RUN_REPORT_URL.format(property=property_id)
    rows: list[tuple[list[str], int]] = []
    while True:
        body = {
            "dateRanges": [{"startDate": start, "endDate": end}],
            "dimensions": [{"name": name} for name in dimensions],
            "metrics": [{"name": "sessions"}],
            "limit": str(GA4_PAGE),
            "offset": str(len(rows)),
        }
        reply = _post(data.http, url, access_token, body)
        page = _list(reply, "rows")
        for row in page:
            values = [_text(v.get("value")) for v in _list(row, "dimensionValues")]
            metrics = _list(row, "metricValues")
            if len(values) == len(dimensions) and metrics:
                rows.append((values, _count(metrics[0].get("value"))))
        total = reply.get("rowCount")
        if not page or not isinstance(total, int) or len(rows) >= total:
            return rows
        if len(rows) >= most_rows:
            raise TooManyRowsError


def gsc_query(
    data: GoogleData,
    access_token: str,
    site: str,
    start: str,
    end: str,
    dimensions: list[str],
    *,
    most_rows: int,
) -> list[tuple[list[str], int, int, float | None]]:
    """Rows of keys, clicks, impressions and average position, for Google web search."""
    url = SEARCH_ANALYTICS_URL.format(site=quote(site, safe=""))
    rows: list[tuple[list[str], int, int, float | None]] = []
    while True:
        body = {
            "startDate": start,
            "endDate": end,
            "dimensions": dimensions,
            "type": "web",
            "dataState": "final",
            "rowLimit": GSC_PAGE,
            "startRow": len(rows),
        }
        page = _list(_post(data.http, url, access_token, body), "rows")
        for row in page:
            keys = row.get("keys")
            if isinstance(keys, list) and len(keys) == len(dimensions):
                position = row.get("position")
                rows.append((
                    [_text(key) for key in keys],
                    _count(row.get("clicks")),
                    _count(row.get("impressions")),
                    float(position) if isinstance(position, int | float) and position > 0 else None,
                ))  # fmt: skip
        if len(page) < GSC_PAGE:
            return rows
        if len(rows) >= most_rows:
            raise TooManyRowsError


def _count(value: Any) -> int:
    try:
        number = round(float(value))
    except (TypeError, ValueError):
        return 0
    return max(number, 0)
