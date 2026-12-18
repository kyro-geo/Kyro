"""Contract test of Google's OAuth web-server flow against its documentation. Calls nothing."""

from collections.abc import Callable
from typing import Any
from urllib.parse import parse_qs, urlsplit

import httpx2
import jwt
import pytest
from kyro_api.google.oauth import (
    GA4_SCOPE,
    GSC_SCOPE,
    REVOKE_URL,
    TOKEN_URL,
    ConsentRevokedError,
    GoogleError,
    GoogleOAuth,
)

CLIENT = "client-123.apps.googleusercontent.com"
SECRET = "made-up-secret"  # noqa: S105
REDIRECT = "http://localhost:3000/settings/google/callback"
REFRESH = "1//made-up-refresh"
ACCESS = "ya29.made-up-access"


def id_token(**claims: Any) -> str:
    base = {
        "iss": "https://accounts.google.com",
        "aud": CLIENT,
        "sub": "1",
        "email": "owner@example.test",
        "email_verified": True,
    }
    return jwt.encode(
        {**base, **claims}, "a-made-up-key-that-is-not-google-at-all", algorithm="HS256"
    )


def token_reply(**fields: Any) -> dict[str, Any]:
    body = {
        "access_token": ACCESS,
        "expires_in": 3599,
        "refresh_token": REFRESH,
        "scope": f"openid {GA4_SCOPE} {GSC_SCOPE} https://www.googleapis.com/auth/userinfo.email",
        "token_type": "Bearer",
        "id_token": id_token(),
    }
    return {key: value for key, value in {**body, **fields}.items() if value is not None}


def oauth(
    reply: dict[str, Any] | Callable[[httpx2.Request], httpx2.Response], status: int = 200
) -> tuple[GoogleOAuth, list[httpx2.Request]]:
    requests: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return reply(request) if callable(reply) else httpx2.Response(status, json=reply)

    return GoogleOAuth(CLIENT, SECRET, REDIRECT, transport=httpx2.MockTransport(handler)), requests


def form(request: httpx2.Request) -> dict[str, str]:
    return {key: values[0] for key, values in parse_qs(request.content.decode()).items()}


def test_the_consent_url_asks_only_for_read_only_scopes() -> None:
    google, _ = oauth({})
    url = urlsplit(google.authorize_url("the-state"))
    assert (
        f"{url.scheme}://{url.netloc}{url.path}" == "https://accounts.google.com/o/oauth2/v2/auth"
    )
    query = {key: values[0] for key, values in parse_qs(url.query).items()}
    assert query == {
        "client_id": CLIENT,
        "redirect_uri": REDIRECT,
        "response_type": "code",
        "scope": f"openid email {GA4_SCOPE} {GSC_SCOPE}",
        "access_type": "offline",
        "prompt": "consent",
        "include_granted_scopes": "true",
        "state": "the-state",
    }
    assert all("readonly" in s for s in query["scope"].split() if s.startswith("https://"))


def test_the_code_exchange_follows_the_documentation() -> None:
    google, requests = oauth(token_reply())
    grant = google.exchange("4/the-code")
    (request,) = requests
    assert str(request.url) == TOKEN_URL
    assert form(request) == {
        "code": "4/the-code",
        "redirect_uri": REDIRECT,
        "grant_type": "authorization_code",
        "client_id": CLIENT,
        "client_secret": SECRET,
    }
    assert grant.refresh_token == REFRESH
    assert grant.access_token == ACCESS
    assert {GA4_SCOPE, GSC_SCOPE} <= grant.scopes
    assert grant.email == "owner@example.test"
    assert REFRESH not in repr(grant) and ACCESS not in repr(grant)


def test_an_unticked_product_is_reported_by_its_scope() -> None:
    google, _ = oauth(token_reply(scope=f"openid {GSC_SCOPE}"))
    assert GA4_SCOPE not in google.exchange("code").scopes


@pytest.mark.parametrize(
    "token",
    [
        id_token(aud="someone-else"),
        id_token(iss="https://evil.example"),
        id_token(email_verified=False),
        "not-a-jwt",
        None,
    ],
)
def test_the_email_is_shown_only_from_a_valid_id_token(token: str | None) -> None:
    google, _ = oauth(token_reply(id_token=token))
    assert google.exchange("code").email is None


def test_no_refresh_token_is_an_error() -> None:
    google, _ = oauth(token_reply(refresh_token=None))
    with pytest.raises(GoogleError) as caught:
        google.exchange("code")
    assert caught.value.code == "google_no_refresh_token"


def test_refresh_returns_the_access_token_and_its_scopes() -> None:
    google, requests = oauth(token_reply(refresh_token=None, scope=GSC_SCOPE))
    assert google.refresh(REFRESH) == (ACCESS, frozenset({GSC_SCOPE}))
    assert form(requests[0]) == {
        "refresh_token": REFRESH,
        "grant_type": "refresh_token",
        "client_id": CLIENT,
        "client_secret": SECRET,
    }


def test_a_revoked_consent_asks_to_reconnect() -> None:
    google, _ = oauth(
        {"error": "invalid_grant", "error_description": "Token has been expired"}, 400
    )
    with pytest.raises(ConsentRevokedError) as caught:
        google.refresh(REFRESH)
    assert caught.value.code == "google_consent_revoked"


@pytest.mark.parametrize(
    ("status", "body", "code", "retry"),
    [
        (401, {"error": "invalid_client"}, "google_client_invalid", False),
        (400, {"error": "invalid_request"}, "google_refused_request", False),
        (500, {}, "google_error", True),
        (429, {}, "google_rate_limit", True),
        (200, {"no": "token"}, "google_bad_answer", True),
    ],
)
def test_errors_carry_only_our_code(
    status: int, body: dict[str, Any], code: str, retry: bool
) -> None:
    google, _ = oauth(body, status)
    with pytest.raises(GoogleError) as caught:
        google.refresh(REFRESH)
    assert (caught.value.code, caught.value.retry) == (code, retry)
    assert REFRESH not in str(caught.value) and SECRET not in str(caught.value)


def test_network_failures_are_retryable() -> None:
    def fail(_: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("down")

    google, _ = oauth(fail)
    with pytest.raises(GoogleError) as caught:
        google.refresh(REFRESH)
    assert caught.value.code == "google_unreachable"
    assert caught.value.retry


@pytest.mark.parametrize(("status", "told"), [(200, True), (400, True), (503, False)])
def test_revoke(status: int, told: bool) -> None:
    google, requests = oauth({}, status)
    assert google.revoke(REFRESH) is told
    assert str(requests[0].url) == REVOKE_URL
    assert form(requests[0]) == {"token": REFRESH}
