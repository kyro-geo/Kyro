"""The PDF report's plan gate: Starter and above, white label on Agency only (FR-8.3, FT-44)."""

from typing import Any
from uuid import uuid4

import psycopg
from fastapi.testclient import TestClient
from seed import insert
from test_agency import agency

Connection = psycopg.Connection[Any]


def report(api: TestClient, db: Connection, plan: str, query: str = "") -> Any:
    user, headers = agency(db, plan)
    brand = insert(db, "brands", user_id=user, domain=f"r-{uuid4().hex[:8]}.example",
                   status="active")  # fmt: skip
    return api.get(f"/api/brands/{brand}/report{query}", headers=headers)


def test_free_has_no_report(api: TestClient, db: Connection) -> None:
    refused = report(api, db, "free")
    assert refused.status_code == 402
    assert refused.json()["detail"]["required_plan"] == "starter"


def test_starter_and_pro_get_the_standard_report(api: TestClient, db: Connection) -> None:
    for plan in ("starter", "pro"):
        body = report(api, db, plan).json()
        assert (body["white_label"], body["white_label_available"]) == (False, False)


def test_white_label_off_agency_is_refused_with_the_plan(api: TestClient, db: Connection) -> None:
    refused = report(api, db, "pro", "?white_label=true")
    assert refused.status_code == 402
    assert refused.json()["detail"]["required_plan"] == "agency"


def test_agency_gets_white_label(api: TestClient, db: Connection) -> None:
    body = report(api, db, "agency", "?white_label=true").json()
    assert (body["white_label"], body["white_label_available"]) == (True, True)
    standard = report(api, db, "agency").json()
    assert (standard["white_label"], standard["white_label_available"]) == (False, True)


def test_another_account_cannot_open_the_report(api: TestClient, db: Connection) -> None:
    owner, _ = agency(db, "pro")
    _, other = agency(db, "pro")
    brand = insert(db, "brands", user_id=owner, domain=f"r-{uuid4().hex[:8]}.example")
    assert api.get(f"/api/brands/{brand}/report", headers=other).status_code == 404
