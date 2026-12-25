"""Two-factor sign-in (FR-10.1, FR-10.19, API-55, D-114): the API refuses a session that still owes
its code, counts the tries, and lets an owner of the team help a customer who lost the phone."""

from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from kyro_api.profile import CODE_TRIES_PER_HOUR
from test_admin_api import admin, audit_rows
from test_brands_api import code, token
from test_profile_api import account, headers, session

Connection = psycopg.Connection[Any]
ATTEMPTS = "/api/account/second-factor/attempts"


def factor(db: Connection, user: UUID, status: str = "verified") -> UUID:
    factor_id = uuid4()
    db.execute(
        "insert into auth.mfa_factors (id, user_id, factor_type, status, created_at, updated_at) "
        "values (%s, %s, 'totp', %s, now(), now())",
        (factor_id, user, status),
    )
    return factor_id


def bearer(user: UUID, session_id: UUID | None = None, **claims: Any) -> dict[str, str]:
    if session_id:
        claims["session_id"] = str(session_id)
    return {"Authorization": f"Bearer {token(user, **claims)}"}


# The check on every request ---------------------------------------------------------------


@pytest.mark.parametrize("aal", ["aal1", None, "", "AAL2", "aal3", 2, True, ["aal2"]])
def test_a_password_alone_opens_nothing(api: TestClient, db: Connection, aal: Any) -> None:
    user = account(db)
    factor(db, user)
    here = session(db, user)
    refused = api.get("/api/account/profile", headers=bearer(user, here, aal=aal))
    assert code(refused) == (403, "second_factor_required")
    assert api.get("/api/account/profile", headers=bearer(user, here, aal="aal2")).is_success


def test_every_route_for_customers_asks_for_the_code(api: TestClient, db: Connection) -> None:
    user = admin(db, "owner")
    factor(db, user)
    auth = bearer(user, aal="aal1")
    checked = 0
    for path, item in api.app.openapi()["paths"].items():  # type: ignore[attr-defined]
        for method, operation in item.items():
            if not operation.get("security") or path == ATTEMPTS:
                continue
            url = path
            for parameter in operation.get("parameters", []):
                if parameter["in"] == "path":
                    url = url.replace("{" + parameter["name"] + "}", str(uuid4()))
            response = api.request(method.upper(), url, headers=auth)
            # 422: the made-up path or the empty body was refused before the account was looked at.
            assert response.status_code in (403, 422), (method, path, response.text)
            if response.status_code == 403:
                assert code(response) == (403, "second_factor_required"), (method, path)
                checked += 1
    assert checked > 100


def test_an_unfinished_set_up_changes_nothing(api: TestClient, db: Connection) -> None:
    user, other = account(db), account(db)
    factor(db, user, "unverified")
    factor(db, other)  # Another account's app is not this account's.
    auth = bearer(user, aal="aal1")
    assert api.get("/api/account/security", headers=auth).json()["two_factor"] is False


def test_settings_says_that_it_is_on(api: TestClient, db: Connection) -> None:
    user = account(db)
    factor(db, user)
    auth = bearer(user, session(db, user), aal="aal2")
    assert api.get("/api/account/security", headers=auth).json()["two_factor"] is True


def test_the_other_checks_still_come_first(api: TestClient, db: Connection) -> None:
    user = account(db)
    factor(db, user)
    ended = bearer(user, uuid4(), aal="aal2")
    for path, method in (("/api/account/profile", "GET"), (ATTEMPTS, "POST")):
        assert code(api.request(method, path, headers=ended)) == (401, "session_expired")
    db.execute("update auth.users set confirmed_at = null where id = %s", (user,))
    assert code(api.post(ATTEMPTS, headers=bearer(user))) == (403, "email_not_verified")
    assert api.post(ATTEMPTS).status_code == 401


def test_every_kind_of_second_factor_counts(api: TestClient, db: Connection) -> None:
    user = account(db)
    db.execute("update auth.mfa_factors set factor_type = 'phone' where id = %s",
               (factor(db, user),))  # fmt: skip
    refused = api.get("/api/account/profile", headers=bearer(user, aal="aal1"))
    assert code(refused) == (403, "second_factor_required")


# The tries --------------------------------------------------------------------------------


def test_the_tries_are_counted_for_the_account(api: TestClient, db: Connection) -> None:
    user, other = account(db), account(db)
    factor(db, user)
    # From any number of sessions, or somebody would sign in again for ten more.
    for _ in range(CODE_TRIES_PER_HOUR):
        response = api.post(ATTEMPTS, headers=bearer(user, session(db, user), aal="aal1"))
        assert (response.status_code, response.content) == (204, b"")
    refused = api.post(ATTEMPTS, headers=bearer(user, session(db, user), aal="aal1"))
    assert code(refused) == (429, "too_many_codes")
    assert api.post(ATTEMPTS, headers=headers(other, None)).status_code == 204
    # An hour later.
    db.execute("update usage_events set scope = 'x' where user_id = %s", (user,))
    assert api.post(ATTEMPTS, headers=bearer(user, aal="aal1")).status_code == 204


# A lost phone -----------------------------------------------------------------------------


def test_only_an_owner_of_the_team_can_turn_it_off_for_somebody(
    api: TestClient, db: Connection
) -> None:
    customer, bystander = account(db), account(db)
    factor(db, customer)
    factor(db, bystander)
    db.execute(
        "update auth.users set encrypted_password = 'old' where id = any(%s)",
        ([customer, bystander],),
    )
    session(db, customer)
    session(db, customer)
    path = f"/api/admin/users/{customer}/second-factor/remove"
    for who in (account(db), admin(db, "viewer"), admin(db, "operator")):
        assert api.post(path, headers=headers(who, None)).status_code == 404
    owner = admin(db, "owner")
    auth = headers(owner, None)
    users = api.get(f"/api/admin/users?search={customer}", headers=auth).json()["users"]
    assert [u["two_factor"] for u in users] == [True]

    assert api.post(path, headers=auth).json() == {"sessions_ended": 2}
    assert api.get("/api/account/profile", headers=bearer(customer, aal="aal1")).is_success
    left = db.execute("select user_id from auth.mfa_factors where user_id = any(%s)",
                      ([customer, bystander],)).fetchall()  # fmt: skip
    assert left == [(bystander,)]
    passwords = dict(
        db.execute(
            "select id, encrypted_password from auth.users where id = any(%s)",
            ([customer, bystander],),
        ).fetchall()
    )
    assert passwords == {customer: "", bystander: "old"}
    assert audit_rows(db, owner) == [
        ("second_factor.remove", "user", str(customer), {"sessions_ended": 2})
    ]
    assert code(api.post(path, headers=auth)) == (409, "no_second_factor")
    missing = f"/api/admin/users/{uuid4()}/second-factor/remove"
    assert api.post(missing, headers=auth).status_code == 404
