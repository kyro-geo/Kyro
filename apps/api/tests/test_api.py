import json

import pytest
from fastapi.testclient import TestClient
from kyro_api import health
from kyro_api.main import create_app
from kyro_api.middleware import CORRELATION_HEADER


def log_lines(capsys: pytest.CaptureFixture[str]) -> list[dict[str, object]]:
    return [json.loads(line) for line in capsys.readouterr().out.splitlines()]


def test_health_returns_and_logs_the_correlation_id(capsys: pytest.CaptureFixture[str]) -> None:
    response = TestClient(create_app()).get(
        "/api/health?email=a@example.com", headers={CORRELATION_HEADER: "request-12345"}
    )
    assert response.json() == {"status": "ok"}
    assert response.headers[CORRELATION_HEADER] == "request-12345"
    (line,) = [line for line in log_lines(capsys) if line["event"] == "request"]
    assert line["correlation_id"] == "request-12345"
    assert (line["route"], line["status"]) == ("/api/health", 200)
    assert "example.com" not in json.dumps(line)


@pytest.mark.parametrize(
    ("database", "redis", "status"),
    [("ok", "ok", 200), ("unavailable", "ok", 503), ("ok", "unavailable", 503)],
)
def test_readiness_needs_both_services(
    monkeypatch: pytest.MonkeyPatch, database: str, redis: str, status: int
) -> None:
    monkeypatch.setattr(health, "check_database", lambda _: database)
    monkeypatch.setattr(health, "check_redis", lambda _: redis)
    response = TestClient(create_app()).get("/api/ready")
    assert response.status_code == status
    assert response.json() == {
        "status": "ok" if status == 200 else "unavailable",
        "database": database,
        "redis": redis,
    }


def test_unexpected_errors_hide_details_and_keep_the_id(
    capsys: pytest.CaptureFixture[str],
) -> None:
    app = create_app()

    @app.get("/boom")
    def boom() -> None:
        raise RuntimeError("internal detail")

    response = TestClient(app).get("/boom")
    assert response.status_code == 500
    assert "internal detail" not in response.text
    assert response.json()["correlation_id"] == response.headers[CORRELATION_HEADER]
    assert {"request_failed", "request"} <= {str(line["event"]) for line in log_lines(capsys)}


def test_the_method_is_public_and_matches_the_code() -> None:
    from kyro_api.measure.stats import CVI_WEIGHTS

    body = TestClient(create_app()).get("/api/method").json()
    weights = body["cvi_weights"]
    assert (weights["measured"], weights["readiness"], weights["google"]) == CVI_WEIGHTS
    assert (body["rerun_low"], body["rerun_high"], body["confidence"]) == (0.2, 0.8, 0.95)
    assert body["validated"] is False
