import pytest
from celery.contrib.testing.worker import start_worker
from kyro_api.logs import bind_correlation_id
from kyro_worker.app import app
from kyro_worker.tasks import ping


def test_job_keeps_the_correlation_id_of_its_caller(monkeypatch: pytest.MonkeyPatch) -> None:
    """Sends the job through a broker to a running worker, both in memory."""
    monkeypatch.setitem(app.conf, "broker_url", "memory://")
    monkeypatch.setitem(app.conf, "result_backend", "cache+memory://")
    with start_worker(app, pool="solo", perform_ping_check=False):
        bind_correlation_id("request-12345")
        assert ping.delay().get(timeout=10) == "request-12345"


def test_job_without_a_caller_gets_its_own_id() -> None:
    assert len(ping.apply().get()) == 36


def test_lost_worker_does_not_lose_jobs() -> None:
    assert app.conf.task_acks_late
    assert app.conf.task_reject_on_worker_lost
    assert app.conf.accept_content == ["json"]


def test_every_scheduled_job_exists() -> None:
    import kyro_worker.tasks  # noqa: F401 - registers the jobs

    for entry in app.conf.beat_schedule.values():
        assert entry["task"] in app.tasks
