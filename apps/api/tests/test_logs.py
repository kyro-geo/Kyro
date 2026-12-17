import json
import logging

import pytest
import structlog
from kyro_api.logs import bind_correlation_id, configure_logging, current_correlation_id


def test_sensitive_values_are_removed_at_any_depth(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("INFO")
    structlog.stdlib.get_logger("test").info(
        "call",
        api_key="k-1",
        user={"email": "a@example.com", "items": [{"access_token": "t-1"}]},
        input_tokens=12,
    )
    output = capsys.readouterr().out
    assert not any(secret in output for secret in ("k-1", "a@example.com", "t-1"))
    assert json.loads(output)["input_tokens"] == 12


@pytest.mark.parametrize("unsafe", [None, "", "short", "x" * 65, 'abcdefgh"\n{"fake":1}'])
def test_unsafe_correlation_ids_are_replaced(unsafe: str | None) -> None:
    correlation_id = bind_correlation_id(unsafe)
    assert correlation_id != unsafe
    assert current_correlation_id() == correlation_id


def test_safe_correlation_id_is_kept() -> None:
    assert bind_correlation_id("request-12345") == "request-12345"


def test_rows_in_database_errors_are_not_logged(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("INFO")
    try:
        raise ValueError("bad row\nDETAIL:  Failing row contains (1, First line\nExample Dental).")
    except ValueError as error:
        structlog.stdlib.get_logger("test").exception("failed")
        logging.getLogger("celery").error("Task raised unexpected: %r", error)
        logging.getLogger("celery").error("Task raised unexpected: %s", error)
    output = capsys.readouterr().out
    assert "Example Dental" not in output
    assert "bad row" in output
