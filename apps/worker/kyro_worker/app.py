"""Celery application: `celery -A kyro_worker.app worker`.

Jobs may run more than once (late acknowledgement, retries), so every job must be idempotent.
"""

from typing import Any

from celery import Celery, signals
from kyro_api.jobs import (
    APPLY_RETENTION,
    CATCH_UP_SHARE_OF_VOICE,
    COMPUTE_VERDICTS,
    CORRELATION_HEADER,
    DIAGNOSE_MEASURED,
    PLAN_GOOGLE_IMPORTS,
    PLAN_KEYWORD_FETCHES,
    PLAN_MEASUREMENTS,
    PLAN_SITEMAP_CHECKS,
    QUEUE_ALERTS,
    QUEUE_RENEWAL_REMINDERS,
    QUEUE_WEEKLY_EMAILS,
    RELEASE_CREDITS,
    SEND_EMAILS,
    SETTLE_CALLS,
    SWEEP_SUBSCRIPTIONS,
)
from kyro_api.logs import (
    bind_correlation_id,
    configure_logging,
    current_correlation_id,
)
from kyro_api.settings import get_settings

settings = get_settings()

app = Celery(
    "kyro",
    broker=settings.redis_url.get_secret_value(),
    backend=settings.redis_url.get_secret_value(),
    include=["kyro_worker.tasks"],
)
app.conf.update(
    # A job is acknowledged only when it ends, so a crashed worker does not lose it.
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    # Only JSON: a message can never carry code to run.
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    # Results that matter are stored in Postgres. Redis keeps the rest for an hour.
    result_expires=3600,
    timezone="UTC",
    enable_utc=True,
    broker_connection_retry_on_startup=True,
    # Run by the `beat` service: exactly one process (infra/docker-compose.yml).
    # Each scheduled job is idempotent.
    beat_schedule={
        "release-expired-credits": {"task": RELEASE_CREDITS, "schedule": 300.0},
        "settle-abandoned-calls": {"task": SETTLE_CALLS, "schedule": 600.0},
        # Hourly, so each time zone's day starts within an hour of midnight.
        "plan-measurements": {"task": PLAN_MEASUREMENTS, "schedule": 3600.0},
        # Each connection is imported once a day; hourly so a failure is retried within the hour.
        "plan-google-imports": {"task": PLAN_GOOGLE_IMPORTS, "schedule": 3600.0},
        # Weeks that ended without a later answer to count them (D-055).
        "catch-up-share-of-voice": {"task": CATCH_UP_SHARE_OF_VOICE, "schedule": 3600.0},
        # Held-out verdicts of the last ended week (FR-8.8); stored answers only, no paid call.
        "compute-verdicts": {"task": COMPUTE_VERDICTS, "schedule": 3600.0},
        # New answers can change which questions are lost (FR-4.1); no paid call.
        "diagnose-measured-brands": {"task": DIAGNOSE_MEASURED, "schedule": 3600.0},
        # Ended trials, cancelled periods and grace periods fit the account to Free (BR-52).
        "sweep-subscriptions": {"task": SWEEP_SUBSCRIPTIONS, "schedule": 3600.0},
        "send-emails": {"task": SEND_EMAILS, "schedule": 60.0},
        "queue-renewal-reminders": {"task": QUEUE_RENEWAL_REMINDERS, "schedule": 86400.0},
        # Hourly: each owner's Monday 08:00 comes at a different hour (FR-8.2).
        "queue-weekly-emails": {"task": QUEUE_WEEKLY_EMAILS, "schedule": 3600.0},
        "apply-retention": {"task": APPLY_RETENTION, "schedule": 86400.0},
        # Off unless DATAFORSEO_ENABLED: the task returns at once (D-094).
        "plan-keyword-fetches": {"task": PLAN_KEYWORD_FETCHES, "schedule": 3600.0},
        # Each competitor's sitemap once a day (FR-3.5); hourly finds the ones due.
        "queue-alerts": {"task": QUEUE_ALERTS, "schedule": 3600.0},
        "plan-sitemap-checks": {"task": PLAN_SITEMAP_CHECKS, "schedule": 3600.0},
    },
)


@signals.setup_logging.connect  # type: ignore[untyped-decorator]
def _setup_logging(**_: Any) -> None:
    configure_logging(settings.log_level)


@signals.before_task_publish.connect  # type: ignore[untyped-decorator]
def _send_correlation_id(headers: dict[str, Any] | None = None, **_: Any) -> None:
    correlation_id = current_correlation_id()
    if headers is not None and correlation_id:
        headers[CORRELATION_HEADER] = correlation_id


@signals.task_prerun.connect  # type: ignore[untyped-decorator]
def _receive_correlation_id(task: Any = None, **_: Any) -> None:
    bind_correlation_id(getattr(task.request, CORRELATION_HEADER, None) if task else None)
