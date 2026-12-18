"""Connecting GA4 and Search Console (FR-8.9, FR-10.17, UC-30, FT-93, FT-117, D-052), against a fake
Google that answers in the documented formats. Nothing is sent to Google."""

from datetime import date
from typing import Any
from urllib.parse import parse_qs, urlsplit

import psycopg
import pytest
from fastapi.testclient import TestClient
from google_fake import REFRESH, FakeGoogle
from kyro_api.google.oauth import GSC_SCOPE
from kyro_api.google.routes import get_google
from seed import insert
from test_brands_api import code, create, login
from test_spot_checks import on_starter

Connection = psycopg.Connection[Any]


@pytest.fixture
def google(api: TestClient) -> FakeGoogle:
    fake = FakeGoogle()
    api.app.dependency_overrides[get_google] = lambda: fake.google  # type: ignore[attr-defined]
    return fake


def starter(db: Connection) -> dict[str, str]:
    headers = login(db)
    on_starter(db, headers)
    return headers


def consent(api: TestClient, path: str, headers: dict[str, str]) -> str:
    response = api.post(f"{path}/google/connect", headers=headers)
    assert response.status_code == 200, response.text
    query = parse_qs(urlsplit(response.json()["url"]).query)
    return query["state"][0]


def connected(api: TestClient, db: Connection, headers: dict[str, str]) -> str:
    path = f"/api/brands/{create(api, headers)['id']}"
    state = consent(api, path, headers)
    body = {"state": state, "code": "4/code"}
    response = api.post("/api/google/callback", json=body, headers=headers)
    assert response.status_code == 200, response.text
    return path


def test_free_sees_the_lock(api: TestClient, db: Connection, google: FakeGoogle) -> None:
    headers = login(db)
    path = f"/api/brands/{create(api, headers)['id']}"
    status = api.get(f"{path}/google", headers=headers).json()
    assert status == {"available": True, "allowed": False, "connections": []}
    response = api.post(f"{path}/google/connect", headers=headers)
    assert code(response) == (402, "plan_required")
    assert response.json()["detail"]["required_plan"] == "starter"
    assert google.calls == []


def test_without_the_teams_setup_nothing_can_connect(api: TestClient, db: Connection) -> None:
    headers = starter(db)
    path = f"/api/brands/{create(api, headers)['id']}"
    assert api.get(f"{path}/google", headers=headers).json()["available"] is False
    assert code(api.post(f"{path}/google/connect", headers=headers)) == (503, "google_unavailable")


def test_connect_choose_and_see_the_connection(
    api: TestClient, db: Connection, google: FakeGoogle
) -> None:
    headers = starter(db)
    path = connected(api, db, headers)
    status = api.get(f"{path}/google", headers=headers).json()
    assert [(c["provider"], c["status"], c["google_email"]) for c in status["connections"]] == [
        ("ga4", "choose_property", "owner@example.test"),
        ("gsc", "choose_property", "owner@example.test"),
    ]
    (sealed,) = db.execute("select ciphertext from google_tokens").fetchone()  # type: ignore[misc]
    assert REFRESH.encode() not in bytes(sealed)

    choices = api.get(f"{path}/google/properties", headers=headers).json()
    assert choices == {
        "ga4": [{"id": "properties/111", "name": "Website", "account": "Example Dental"}],
        "gsc": [{"id": "sc-domain:shop.example.com", "name": "shop.example.com", "account": None}],
    }
    chosen = api.put(f"{path}/google/ga4", json={"property": "properties/111"}, headers=headers)
    assert chosen.status_code == 200, chosen.text
    assert (chosen.json()["status"], chosen.json()["property_name"]) == ("active", "Website")


def test_only_listed_properties_can_be_chosen(
    api: TestClient, db: Connection, google: FakeGoogle
) -> None:
    headers = starter(db)
    path = connected(api, db, headers)
    for product, value in (("ga4", "properties/999"), ("gsc", "https://other.example/")):
        response = api.put(f"{path}/google/{product}", json={"property": value}, headers=headers)
        assert code(response) == (409, "google_property_unknown")


def test_a_state_works_once_for_its_own_user_only(
    api: TestClient, db: Connection, google: FakeGoogle
) -> None:
    headers = starter(db)
    path = f"/api/brands/{create(api, headers)['id']}"
    state = consent(api, path, headers)
    body = {"state": state, "code": "4/code"}
    stranger = starter(db)
    assert code(api.post("/api/google/callback", json=body, headers=stranger)) == (
        400, "google_state_invalid",
    )  # fmt: skip
    assert api.post("/api/google/callback", json=body, headers=headers).status_code == 200
    assert code(api.post("/api/google/callback", json=body, headers=headers)) == (
        400, "google_state_invalid",
    )  # fmt: skip
    assert db.execute("select count(*) from oauth_states where used_at is null").fetchone() == (0,)


def test_an_expired_state_is_refused(api: TestClient, db: Connection, google: FakeGoogle) -> None:
    headers = starter(db)
    path = f"/api/brands/{create(api, headers)['id']}"
    state = consent(api, path, headers)
    db.execute("update oauth_states set expires_at = now() - interval '1 second'")
    response = api.post("/api/google/callback", json={"state": state, "code": "c"}, headers=headers)
    assert code(response) == (400, "google_state_invalid")
    assert "/token" not in " ".join(google.calls)


def test_too_many_open_windows(api: TestClient, db: Connection, google: FakeGoogle) -> None:
    headers = starter(db)
    path = f"/api/brands/{create(api, headers)['id']}"
    for _ in range(5):
        consent(api, path, headers)
    assert code(api.post(f"{path}/google/connect", headers=headers)) == (429, "too_many_attempts")


def test_a_refused_consent_stores_nothing(
    api: TestClient, db: Connection, google: FakeGoogle
) -> None:
    headers = starter(db)
    path = f"/api/brands/{create(api, headers)['id']}"
    body = {"state": consent(api, path, headers), "error": "access_denied"}
    assert code(api.post("/api/google/callback", json=body, headers=headers)) == (
        409, "google_consent_denied",
    )  # fmt: skip
    assert api.get(f"{path}/google", headers=headers).json()["connections"] == []


def test_an_unticked_product_is_not_connected(
    api: TestClient, db: Connection, google: FakeGoogle
) -> None:
    headers = starter(db)
    google.scopes = f"openid {GSC_SCOPE}"
    path = connected(api, db, headers)
    status = api.get(f"{path}/google", headers=headers).json()
    assert [c["provider"] for c in status["connections"]] == ["gsc"]
    assert api.get(f"{path}/google/properties", headers=headers).json()["ga4"] is None
    google.scopes = "openid email"
    state = consent(api, path, headers)
    response = api.post("/api/google/callback", json={"state": state, "code": "c"}, headers=headers)
    assert code(response) == (409, "google_no_access")


def test_a_revoked_consent_asks_to_reconnect_and_keeps_history(
    api: TestClient, db: Connection, google: FakeGoogle
) -> None:
    headers = starter(db)
    path = connected(api, db, headers)
    api.put(f"{path}/google/gsc", json={"property": "sc-domain:shop.example.com"}, headers=headers)
    brand = path.rsplit("/", 1)[1]
    insert(db, "gsc_daily", brand_id=brand, date=date(2026, 12, 1), clicks=4, impressions=50)
    google.revoked = True
    response = api.get(f"{path}/google/properties", headers=headers)
    assert code(response) == (409, "google_reconnect")
    status = {
        c["provider"]: c for c in api.get(f"{path}/google", headers=headers).json()["connections"]
    }
    assert (status["gsc"]["status"], status["gsc"]["error_code"]) == (
        "reconnect", "google_consent_revoked",
    )  # fmt: skip
    assert status["ga4"]["status"] == "choose_property"
    assert db.execute(
        "select count(*) from gsc_daily where brand_id = %s", (brand,)
    ).fetchone() == (1,)
    # Connecting again keeps the chosen site and makes it active.
    google.revoked = False
    api.post("/api/google/callback", json={"state": consent(api, path, headers), "code": "c"},
             headers=headers)  # fmt: skip
    status = {
        c["provider"]: c for c in api.get(f"{path}/google", headers=headers).json()["connections"]
    }
    assert (status["gsc"]["status"], status["gsc"]["error_code"]) == ("active", None)


def test_choosing_another_property_drops_the_old_ones_data(
    api: TestClient, db: Connection, google: FakeGoogle
) -> None:
    headers = starter(db)
    path = connected(api, db, headers)
    brand = path.rsplit("/", 1)[1]
    db.execute(
        "update google_connections set property = 'sc-domain:old.example', status = 'active', "
        "imported_through = '2026-12-01' where brand_id = %s and provider = 'gsc'",
        (brand,),
    )
    insert(db, "gsc_daily", brand_id=brand, date=date(2026, 12, 1), clicks=4, impressions=50)
    insert(db, "ga4_daily", brand_id=brand, date=date(2026, 12, 1), sessions=9)
    api.put(f"{path}/google/gsc", json={"property": "sc-domain:shop.example.com"}, headers=headers)
    assert db.execute(
        "select count(*) from gsc_daily where brand_id = %s", (brand,)
    ).fetchone() == (0,)
    assert db.execute(
        "select count(*) from ga4_daily where brand_id = %s", (brand,)
    ).fetchone() == (1,)
    assert db.execute(
        "select imported_through from google_connections where brand_id = %s and provider = 'gsc'",
        (brand,),
    ).fetchone() == (None,)


@pytest.mark.parametrize("delete_data", [False, True])
def test_disconnect_revokes_and_keeps_history_unless_asked(
    api: TestClient, db: Connection, google: FakeGoogle, delete_data: bool
) -> None:
    headers = starter(db)
    path = connected(api, db, headers)
    brand = path.rsplit("/", 1)[1]
    insert(db, "ga4_daily", brand_id=brand, date=date(2026, 12, 1), sessions=9)
    response = api.delete(f"{path}/google?delete_data={str(delete_data).lower()}", headers=headers)
    assert response.json() == {"revoked_at_google": True}
    assert google.calls[-1].endswith("/revoke")
    assert db.execute(
        "select count(*) from google_tokens where brand_id = %s", (brand,)
    ).fetchone() == (0,)
    assert api.get(f"{path}/google", headers=headers).json()["connections"] == []
    kept = db.execute("select count(*) from ga4_daily where brand_id = %s", (brand,)).fetchone()
    assert kept == ((0,) if delete_data else (1,))


def test_disconnect_does_not_end_another_brands_consent(
    api: TestClient, db: Connection, google: FakeGoogle
) -> None:
    """Google ends every token of an account for one client at once."""
    path = connected(api, db, starter(db))
    other = starter(db)
    other_path = f"/api/brands/{create(api, other, 'other.example.com')['id']}"
    api.post("/api/google/callback", json={"state": consent(api, other_path, other), "code": "c"},
             headers=other)  # fmt: skip
    assert api.delete(f"{other_path}/google", headers=other).json() == {"revoked_at_google": False}
    assert not google.calls[-1].endswith("/revoke")
    assert path


def test_another_accounts_brand_is_not_found(
    api: TestClient, db: Connection, google: FakeGoogle
) -> None:
    path = connected(api, db, starter(db))
    stranger = starter(db)
    for method, suffix in (("get", ""), ("post", "/connect"), ("get", "/properties"),
                           ("delete", "")):  # fmt: skip
        response = api.request(method.upper(), f"{path}/google{suffix}", headers=stranger)
        assert code(response) == (404, "brand_not_found")
    put = api.put(f"{path}/google/gsc", json={"property": "x"}, headers=stranger)
    assert code(put) == (404, "brand_not_found")


def test_an_archived_brand_can_still_be_disconnected(
    api: TestClient, db: Connection, google: FakeGoogle
) -> None:
    headers = starter(db)
    path = connected(api, db, headers)
    brand = path.rsplit("/", 1)[1]
    db.execute("update brands set status = 'archived', archived_at = now() where id = %s", (brand,))
    assert api.delete(f"{path}/google", headers=headers).json() == {"revoked_at_google": True}
    assert db.execute(
        "select count(*) from google_tokens where brand_id = %s", (brand,)
    ).fetchone() == (0,)


def test_disconnect_cancels_open_google_windows(
    api: TestClient, db: Connection, google: FakeGoogle
) -> None:
    headers = starter(db)
    path = connected(api, db, headers)
    state = consent(api, path, headers)
    api.delete(f"{path}/google", headers=headers)
    response = api.post("/api/google/callback", json={"state": state, "code": "c"}, headers=headers)
    assert code(response) == (400, "google_state_invalid")
    assert api.get(f"{path}/google", headers=headers).json()["connections"] == []


def test_another_google_account_chooses_again_and_drops_the_old_data(
    api: TestClient, db: Connection, google: FakeGoogle
) -> None:
    headers = starter(db)
    path = connected(api, db, headers)
    brand = path.rsplit("/", 1)[1]
    api.put(f"{path}/google/gsc", json={"property": "sc-domain:shop.example.com"}, headers=headers)
    insert(db, "gsc_daily", brand_id=brand, date=date(2026, 12, 1), clicks=4, impressions=50)
    google.email = "someone-else@example.test"
    api.post("/api/google/callback", json={"state": consent(api, path, headers), "code": "c"},
             headers=headers)  # fmt: skip
    status = {
        c["provider"]: c for c in api.get(f"{path}/google", headers=headers).json()["connections"]
    }
    assert (status["gsc"]["status"], status["gsc"]["property"]) == ("choose_property", None)
    assert db.execute(
        "select count(*) from gsc_daily where brand_id = %s", (brand,)
    ).fetchone() == (0,)
