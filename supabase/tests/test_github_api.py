"""GitHub pull requests on the API (FR-4.6, API-11, BR-15, D-065): installation proven by the
user's own GitHub code, repository from the installation, a pull request from a `kyro/` branch.
GitHub is the recorded fake from the unit tests; nothing is called."""

import re
from typing import Any
from urllib.parse import parse_qs, urlsplit

import httpx2
import psycopg
from fastapi.testclient import TestClient
from kyro_api.improve.github import GitHubApp
from kyro_api.improve.github_routes import get_github
from test_export import accepted_job
from test_generation import forget_calls, settings  # noqa: F401  (fixtures)
from tests.test_github import PEM, FakeGitHub  # type: ignore[import-not-found]

Connection = psycopg.Connection[Any]


def with_github(api: TestClient, fake: FakeGitHub) -> None:
    app = GitHubApp("123", PEM, "kyro-test", "Iv1.test", "test-secret",
                    transport=httpx2.MockTransport(fake))  # fmt: skip
    api.app.dependency_overrides[get_github] = lambda: app  # type: ignore[attr-defined]


def connect(api: TestClient, path: str, headers: dict, code: str = "good") -> Any:  # type: ignore[type-arg]
    url = api.post(f"{path}/github/connect", headers=headers).json()["url"]
    state = parse_qs(urlsplit(url).query)["state"][0]
    return api.post(
        "/api/github/callback",
        json={"state": state, "installation_id": 7, "code": code},
        headers=headers,
    )


def test_off_until_the_app_is_registered(api: TestClient, db: Connection) -> None:
    path, headers, _ = accepted_job(api, db)
    assert api.get(f"{path}/github", headers=headers).json()["available"] is False
    assert api.post(f"{path}/github/connect", headers=headers).status_code == 503


def test_a_pull_request_end_to_end(api: TestClient, db: Connection) -> None:
    fake = FakeGitHub(text="<p>Our fees are fair.</p>\n")
    with_github(api, fake)
    path, headers, job = accepted_job(api, db)
    connected = connect(api, path, headers)
    # GitHub gave access to one repository this user can push to, so nothing is left to choose.
    assert (connected.status_code, connected.json()["repository"]) == (200, "zafar/site")
    assert api.get(f"{path}/github/repositories", headers=headers).json() == ["zafar/site"]
    for other in ("someone/else", "zafar/billing"):  # billing: the user cannot push there.
        bad = api.put(f"{path}/github", json={"repository": other}, headers=headers)
        assert bad.status_code == 409
    assert api.put(f"{path}/github", json={"repository": "zafar/site"},
                   headers=headers).status_code == 200  # fmt: skip
    change = api.post(f"{path}/opt-jobs/{job}/change-set", headers=headers).json()["id"]
    unsafe = api.post(f"{path}/change-sets/{change}/pull-request", json={"path": "../x"},
                      headers=headers)  # fmt: skip
    assert unsafe.status_code == 422
    pull = api.post(f"{path}/change-sets/{change}/pull-request",
                    json={"path": "pages/fees.html"}, headers=headers)  # fmt: skip
    assert pull.status_code == 200, pull.text
    assert re.fullmatch(r"kyro/change-[0-9a-f]{16}", pull.json()["branch"])
    assert pull.json()["base"] == "main" and fake.files["main"] == "<p>Our fees are fair.</p>\n"
    assert not any("merge" in p for _, p, _ in fake.calls)
    row = db.execute("select export_kind, export_ref from change_sets where id = %s",
                     (change,)).fetchone()  # fmt: skip
    assert row == ("pull_request", pull.json()["url"])


def test_a_state_and_installation_must_be_the_user_s(api: TestClient, db: Connection) -> None:
    with_github(api, FakeGitHub())
    path, headers, _ = accepted_job(api, db)
    assert connect(api, path, headers, code="stolen").status_code == 409
    url = api.post(f"{path}/github/connect", headers=headers).json()["url"]
    state = parse_qs(urlsplit(url).query)["state"][0]
    other_path, other_headers, _ = accepted_job(api, db)
    stolen = api.post("/api/github/callback",
                      json={"state": state, "installation_id": 7, "code": "good"},
                      headers=other_headers)  # fmt: skip
    assert stolen.status_code == 400
    google = api.post("/api/google/callback", json={"state": state, "code": "x"}, headers=headers)
    assert google.status_code in (400, 503)  # A GitHub state never works for Google.
    assert db.execute("select count(*) from github_connections where brand_id in "
                      "(select id from brands where id::text = any(%s))",
                      ([path.rsplit("/", 1)[1], other_path.rsplit("/", 1)[1]],)
                      ).fetchone() == (0,)  # fmt: skip
