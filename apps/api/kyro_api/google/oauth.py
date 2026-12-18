"""Google's OAuth 2.0 web-server flow, read-only scopes only (D-052).

Endpoints and behaviour follow Google's documentation as read on 18 December 2026
(developers.google.com/identity/protocols/oauth2/web-server):
- `access_type=offline` returns a refresh token; `prompt=consent` makes Google return one on every
  consent, not only the first.
- The user may untick a scope, so the granted scopes are read from the token reply.
- A revoked or expired refresh token is refused with `invalid_grant`.

Tokens, codes and Google's reply bodies never appear in exceptions or logs.
"""

from dataclasses import dataclass
from typing import Any
from urllib.parse import urlencode

import httpx2
import jwt

AUTHORIZE_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"  # noqa: S105 - an address, not a secret
REVOKE_URL = "https://oauth2.googleapis.com/revoke"
GA4_SCOPE = "https://www.googleapis.com/auth/analytics.readonly"
GSC_SCOPE = "https://www.googleapis.com/auth/webmasters.readonly"
PRODUCT_SCOPES = {"ga4": GA4_SCOPE, "gsc": GSC_SCOPE}
# Read-only data, plus the account's email address to show which account is connected.
SCOPES = ("openid", "email", GA4_SCOPE, GSC_SCOPE)
ISSUERS = ("https://accounts.google.com", "accounts.google.com")
TIMEOUT = httpx2.Timeout(30, connect=10)


class GoogleError(Exception):
    """`code` is ours and safe to store and show."""

    def __init__(self, code: str, *, retry: bool = False) -> None:
        super().__init__(code)
        self.code = code
        self.retry = retry


class ConsentRevokedError(GoogleError):
    """The customer revoked access, or the refresh token expired: they must connect again."""

    def __init__(self) -> None:
        super().__init__("google_consent_revoked")


@dataclass(frozen=True, repr=False)
class Grant:
    refresh_token: str
    access_token: str
    scopes: frozenset[str]
    email: str | None

    def __repr__(self) -> str:  # Never print a token, even in a traceback.
        return f"Grant(scopes={sorted(self.scopes)}, email=…)"


def client(transport: httpx2.BaseTransport | None = None) -> httpx2.Client:
    return httpx2.Client(timeout=TIMEOUT, transport=transport, trust_env=False)


def reply_json(response: httpx2.Response) -> dict[str, Any]:
    try:
        body = response.json()
    except ValueError:
        body = None
    if not isinstance(body, dict):
        raise GoogleError("google_bad_answer", retry=True)
    return body


def status_error(response: httpx2.Response) -> GoogleError:
    status = response.status_code
    if status in (401, 403):
        return GoogleError("google_access_denied")
    if status == 429:
        return GoogleError("google_rate_limit", retry=True)
    if status >= 500:
        return GoogleError("google_error", retry=True)
    return GoogleError("google_refused_request")


def send(http: httpx2.Client, method: str, url: str, **kwargs: Any) -> httpx2.Response:
    try:
        return http.request(method, url, **kwargs)
    except httpx2.TimeoutException:
        raise GoogleError("google_timeout", retry=True) from None
    except httpx2.HTTPError:
        raise GoogleError("google_unreachable", retry=True) from None


class GoogleOAuth:
    def __init__(
        self,
        client_id: str,
        client_secret: str,
        redirect_uri: str,
        *,
        transport: httpx2.BaseTransport | None = None,
    ) -> None:
        self._client_id = client_id
        self._secret = client_secret
        self.redirect_uri = redirect_uri
        self._http = client(transport)

    def authorize_url(self, state: str) -> str:
        query = {
            "client_id": self._client_id,
            "redirect_uri": self.redirect_uri,
            "response_type": "code",
            "scope": " ".join(SCOPES),
            "access_type": "offline",
            "prompt": "consent",
            "include_granted_scopes": "true",
            "state": state,
        }
        return f"{AUTHORIZE_URL}?{urlencode(query)}"

    def _token(self, form: dict[str, str]) -> dict[str, Any]:
        form = {**form, "client_id": self._client_id, "client_secret": self._secret}
        response = send(self._http, "POST", TOKEN_URL, data=form)
        if response.status_code == 400 or response.status_code == 401:
            error = reply_json(response).get("error") if response.content else None
            if error == "invalid_grant":
                raise ConsentRevokedError
            if error in ("invalid_client", "unauthorized_client"):
                raise GoogleError("google_client_invalid")  # The team's client, not the customer.
            raise GoogleError("google_refused_request")
        if response.status_code != 200:
            raise status_error(response)
        body = reply_json(response)
        if not isinstance(body.get("access_token"), str) or not body["access_token"]:
            raise GoogleError("google_bad_answer", retry=True)
        return body

    def exchange(self, code: str) -> Grant:
        """The code from the consent redirect. Used once: Google refuses a second exchange."""
        body = self._token(
            {"code": code, "redirect_uri": self.redirect_uri, "grant_type": "authorization_code"}
        )
        refresh = body.get("refresh_token")
        if not isinstance(refresh, str) or not refresh:
            raise GoogleError("google_no_refresh_token")
        return Grant(
            refresh_token=refresh,
            access_token=body["access_token"],
            scopes=_scopes(body),
            email=self._email(body.get("id_token")),
        )

    def refresh(self, refresh_token: str) -> tuple[str, frozenset[str]]:
        """A short-lived access token, and the scopes it still has."""
        body = self._token({"refresh_token": refresh_token, "grant_type": "refresh_token"})
        return body["access_token"], _scopes(body)

    def revoke(self, token: str) -> bool:
        """Ends the consent at Google. False when Google could not be told; the token is deleted
        on Kyro's side either way. A 400 means the token was already invalid."""
        try:
            response = send(self._http, "POST", REVOKE_URL, data={"token": token})
        except GoogleError:
            return False
        return response.status_code in (200, 400)

    def _email(self, id_token: Any) -> str | None:
        """The ID token comes straight from Google's token endpoint over TLS, so its signature
        need not be checked (OpenID Connect Core 3.1.3.7); its audience and issuer still are."""
        if not isinstance(id_token, str):
            return None
        try:
            claims = jwt.decode(id_token, options={"verify_signature": False})
        except jwt.PyJWTError:
            return None
        if claims.get("aud") != self._client_id or claims.get("iss") not in ISSUERS:
            return None
        email = claims.get("email")
        if not isinstance(email, str) or claims.get("email_verified") is not True:
            return None
        return email[:320]


def _scopes(body: dict[str, Any]) -> frozenset[str]:
    scope = body.get("scope")
    return frozenset(scope.split()) if isinstance(scope, str) else frozenset()
