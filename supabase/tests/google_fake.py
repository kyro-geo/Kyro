"""A fake Google that answers in the documented formats (D-052). Nothing is sent to Google."""

import json
from typing import Any

import httpx2
import jwt
from kyro_api.google.data import GoogleData
from kyro_api.google.oauth import GA4_SCOPE, GSC_SCOPE, GoogleOAuth
from kyro_api.google.store import Google
from kyro_api.google.tokens import TokenBox, new_key

CLIENT = "client-1.apps.googleusercontent.com"
REFRESH = "1//refresh-made-up"
ACCESS = "ya29.access-made-up"


class FakeGoogle:
    """Google's token, Admin and Search Console endpoints, as documented."""

    def __init__(self) -> None:
        self.scopes = f"openid {GA4_SCOPE} {GSC_SCOPE}"
        self.email = "owner@example.test"
        self.revoked = False
        self.calls: list[str] = []
        self.bodies: list[dict[str, Any]] = []
        self.report_status = 200
        # GA4: (dimension values, sessions). Search Console: (keys, clicks, impressions, position).
        self.ga4_daily: list[tuple[list[str], int]] = []
        self.ga4_detail: list[tuple[list[str], int]] = []
        self.gsc: dict[tuple[str, ...], list[tuple[list[str], int, int, float]]] = {
            ("date",): [],
            ("date", "country"): [],
            ("date", "page", "query"): [],
        }
        transport = httpx2.MockTransport(self.handle)
        self.google = Google(
            GoogleOAuth(
                CLIENT, "secret", "http://web/settings/google/callback", transport=transport
            ),
            TokenBox(f"k1:{new_key()}"),
            GoogleData(transport=transport),
        )

    def handle(self, request: httpx2.Request) -> httpx2.Response:
        url = str(request.url)
        self.calls.append(url.split("?")[0])
        if url.endswith("/revoke"):
            return httpx2.Response(200)
        if url.endswith("/token"):
            if self.revoked:
                return httpx2.Response(400, json={"error": "invalid_grant"})
            claims = {"iss": "https://accounts.google.com", "aud": CLIENT,
                      "email": self.email, "email_verified": True}  # fmt: skip
            return httpx2.Response(
                200,
                json={
                    "access_token": ACCESS,
                    "refresh_token": REFRESH,
                    "expires_in": 3599,
                    "scope": self.scopes,
                    "id_token": jwt.encode(claims, "k" * 32, algorithm="HS256"),
                },
            )
        assert request.headers["authorization"] == f"Bearer {ACCESS}"
        if "accountSummaries" in url:
            return httpx2.Response(200, json={"accountSummaries": [{
                "account": "accounts/1", "displayName": "Example Dental",
                "propertySummaries": [{"property": "properties/111", "displayName": "Website"}],
            }]})  # fmt: skip
        if url.endswith("/webmasters/v3/sites"):
            return httpx2.Response(200, json={"siteEntry": [
                {"siteUrl": "sc-domain:shop.example.com", "permissionLevel": "siteOwner"},
                {"siteUrl": "https://other.example/", "permissionLevel": "siteUnverifiedUser"},
            ]})  # fmt: skip
        if ":runReport" in url:
            return self.run_report(json.loads(request.content))
        if url.endswith("/searchAnalytics/query"):
            return self.search(json.loads(request.content))
        return httpx2.Response(404)

    def run_report(self, body: dict[str, Any]) -> httpx2.Response:
        if self.report_status != 200:
            return httpx2.Response(self.report_status, json={"error": {"code": self.report_status}})
        self.bodies.append(body)
        names = [d["name"] for d in body["dimensions"]]
        rows = self.ga4_daily if names == ["date"] else self.ga4_detail
        offset, limit = int(body.get("offset", "0")), int(body["limit"])
        page = rows[offset : offset + limit]
        return httpx2.Response(200, json={
            "dimensionHeaders": [{"name": n} for n in names],
            "metricHeaders": [{"name": "sessions", "type": "TYPE_INTEGER"}],
            "rows": [{"dimensionValues": [{"value": v} for v in keys],
                      "metricValues": [{"value": str(n)}]} for keys, n in page],
            **({"rowCount": len(rows)} if rows else {}),
        })  # fmt: skip

    def search(self, body: dict[str, Any]) -> httpx2.Response:
        if self.report_status != 200:
            return httpx2.Response(self.report_status, json={"error": {"code": self.report_status}})
        self.bodies.append(body)
        rows = self.gsc[tuple(body["dimensions"])]
        start, limit = body["startRow"], body["rowLimit"]
        return httpx2.Response(200, json={"rows": [
            {"keys": keys, "clicks": c, "impressions": i, "ctr": c / i if i else 0, "position": p}
            for keys, c, i, p in rows[start : start + limit]
        ], "responseAggregationType": "byProperty"})  # fmt: skip
