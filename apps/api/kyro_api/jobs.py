"""Sends jobs to the worker by name: the API does not import the worker's code."""

from functools import lru_cache
from typing import Protocol

from celery import Celery
from kombu.exceptions import OperationalError

from kyro_api.logs import current_correlation_id
from kyro_api.settings import get_settings

# Not "correlation_id": Celery already uses that name for the job's own ID.
CORRELATION_HEADER = "kyro_correlation_id"
CRAWL = "kyro.crawl"
READINESS = "kyro.readiness"
MEASURE = "kyro.measure"
CHECK_ACCURACY = "kyro.check_accuracy"
PLAN_MEASUREMENTS = "kyro.plan_measurements"
RELEASE_CREDITS = "kyro.release_expired_credits"
SETTLE_CALLS = "kyro.settle_abandoned_calls"
IMPORT_GOOGLE = "kyro.import_google"
PLAN_GOOGLE_IMPORTS = "kyro.plan_google_imports"
SHARE_OF_VOICE = "kyro.share_of_voice"
CATCH_UP_SHARE_OF_VOICE = "kyro.catch_up_share_of_voice"
COMPUTE_VERDICTS = "kyro.compute_verdicts"
TOPIC_GAPS = "kyro.topic_gaps"
DIAGNOSE = "kyro.diagnose"
DIAGNOSE_MEASURED = "kyro.diagnose_measured"
GENERATE = "kyro.generate_edits"
GENERATE_ARTICLE = "kyro.generate_article"
CHECK_PAGE_BATCH = "kyro.check_page_batch"
GENERATE_PAGES = "kyro.generate_pages"
SWEEP_SUBSCRIPTIONS = "kyro.sweep_subscriptions"
SEND_EMAILS = "kyro.send_emails"
QUEUE_RENEWAL_REMINDERS = "kyro.queue_renewal_reminders"
QUEUE_WEEKLY_EMAILS = "kyro.queue_weekly_emails"
APPLY_RETENTION = "kyro.apply_retention"
FETCH_KEYWORDS = "kyro.fetch_keywords"
PLAN_KEYWORD_FETCHES = "kyro.plan_keyword_fetches"
CHECK_SITEMAPS = "kyro.check_sitemaps"
PLAN_SITEMAP_CHECKS = "kyro.plan_sitemap_checks"
QUEUE_ALERTS = "kyro.queue_alerts"


class QueueUnavailableError(Exception):
    pass


class Queue(Protocol):
    def __call__(self, job: str, id: str) -> None:
        """Queue a job for one row, or QueueUnavailableError. It may run more than once."""
        ...


@lru_cache
def _client() -> Celery:
    client = Celery("kyro-api", broker=get_settings().redis_url.get_secret_value())
    client.conf.update(
        task_serializer="json",
        # A customer waits for the answer, so give up soon.
        broker_transport_options={"socket_timeout": 3, "socket_connect_timeout": 3},
        task_publish_retry_policy={"max_retries": 1, "interval_start": 0},
    )
    return client


def send(job: str, id: str) -> None:
    try:
        _client().send_task(
            job,
            args=[id],
            headers={CORRELATION_HEADER: current_correlation_id()},
            ignore_result=True,
        )
    except (OperationalError, OSError) as error:
        raise QueueUnavailableError from error


def get_queue() -> Queue:
    return send
