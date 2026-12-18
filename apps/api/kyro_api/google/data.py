"""Google's read-only data APIs: which GA4 properties and Search Console sites the consent reaches.

Formats follow Google's documentation as read on 18 December 2026 (D-052):
- GA4 Admin API `GET analyticsadmin.googleapis.com/v1beta/accountSummaries`: pages of at most 200,
  each summary with `propertySummaries[]` of `property` ("properties/123") and `displayName`.
- Search Console `GET www.googleapis.com/webmasters/v3/sites`: `siteEntry[]` of `siteUrl` and
  `permissionLevel`. Unverified sites have no data, so they are not offered.
"""

from dataclasses import dataclass
from typing import Any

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
        self._http = client(transport)

    def _get(self, url: str, access_token: str, params: dict[str, Any]) -> dict[str, Any]:
        headers = {"Authorization": f"Bearer {access_token}"}
        response = send(self._http, "GET", url, params=params, headers=headers)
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
