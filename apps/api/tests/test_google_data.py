"""Contract test of the property lists against Google's documented formats. Calls nothing."""

from typing import Any

import httpx2
import pytest
from kyro_api.google.data import ACCOUNT_SUMMARIES_URL, SITES_URL, GoogleData, Property
from kyro_api.google.oauth import GoogleError


def data(pages: list[dict[str, Any]], status: int = 200) -> tuple[GoogleData, list[httpx2.Request]]:
    requests: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return httpx2.Response(status, json=pages[min(len(requests), len(pages)) - 1])

    return GoogleData(transport=httpx2.MockTransport(handler)), requests


def summary(prop: str, name: str = "Site") -> dict[str, Any]:
    return {
        "displayName": "Account",
        "propertySummaries": [{"property": prop, "displayName": name}],
    }


def test_ga4_properties_follow_pages_and_skip_odd_ids() -> None:
    google, requests = data([
        {"accountSummaries": [summary("properties/1")], "nextPageToken": "p2"},
        {"accountSummaries": [summary("properties/2"), summary("accounts/9"), "junk"]},
    ])  # fmt: skip
    found = google.ga4_properties("token")
    assert found == [
        Property("properties/1", "Site", "Account"),
        Property("properties/2", "Site", "Account"),
    ]
    assert str(requests[0].url) == f"{ACCOUNT_SUMMARIES_URL}?pageSize=200"
    assert requests[1].url.params["pageToken"] == "p2"
    assert requests[0].headers["authorization"] == "Bearer token"


def test_a_reply_that_never_ends_is_cut_off() -> None:
    google, _ = data([{"accountSummaries": [], "nextPageToken": "again"}])
    with pytest.raises(GoogleError) as caught:
        google.ga4_properties("token")
    assert caught.value.code == "google_too_many_properties"


def test_only_verified_sites_are_offered() -> None:
    google, requests = data([{"siteEntry": [
        {"siteUrl": "sc-domain:a.example", "permissionLevel": "siteOwner"},
        {"siteUrl": "https://b.example/", "permissionLevel": "siteRestrictedUser"},
        {"siteUrl": "https://c.example/", "permissionLevel": "siteUnverifiedUser"},
    ]}])  # fmt: skip
    assert google.gsc_sites("token") == [
        Property("sc-domain:a.example", "a.example"),
        Property("https://b.example/", "https://b.example/"),
    ]
    assert str(requests[0].url) == SITES_URL


def test_no_sites_is_an_empty_list() -> None:
    assert data([{}])[0].gsc_sites("token") == []


@pytest.mark.parametrize(("status", "code"), [(403, "google_access_denied"), (500, "google_error")])
def test_errors(status: int, code: str) -> None:
    with pytest.raises(GoogleError) as caught:
        data([{}], status)[0].gsc_sites("token")
    assert caught.value.code == code
