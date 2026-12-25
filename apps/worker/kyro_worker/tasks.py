"""Background jobs. Each takes the ID of a row, and can safely run more than once."""

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from typing import Any
from uuid import UUID

import psycopg
import structlog
from kyro_api import (
    alerts,
    credits,
    jobs,
    mail,
    monthly,
    new_pages,
    outcomes,
    pipeline,
    retention,
    weekly,
)
from kyro_api.billing import plans as billing_plans
from kyro_api.blog import generation as blog_generation
from kyro_api.blog import live as blog_live
from kyro_api.crawler.embed import local_embedder
from kyro_api.crawler.network import Fetcher
from kyro_api.google import store as google_store
from kyro_api.google.importer import due_brands, import_brand
from kyro_api.google.store import Google
from kyro_api.improve import generation, live
from kyro_api.improve.evidence import refresh_crawled_facts
from kyro_api.improve.store import diagnose_brand, measured_since_diagnosis
from kyro_api.improve.writer import Writer
from kyro_api.keywords import store as keyword_store
from kyro_api.keywords.providers import DataForSEO
from kyro_api.logs import current_correlation_id
from kyro_api.measure import registry
from kyro_api.measure.accuracy import Checker
from kyro_api.measure.accuracy import check as check_claims
from kyro_api.measure.engines import Engine
from kyro_api.measure.openai import OpenAI
from kyro_api.measure.parse import Reader
from kyro_api.measure.run import measure as measure_one
from kyro_api.measure.run import score_week
from kyro_api.measure.schedule import plan_due, plan_rerun
from kyro_api.measure.sov import recent_weeks, snapshot_week, unsnapshotted
from kyro_api.measure.spend import SpendGuard, settle_abandoned_calls
from kyro_api.offsite import progress as offsite_progress
from kyro_api.page_builder import checks as page_checks
from kyro_api.page_builder import generation as page_generation
from kyro_api.page_builder import live as page_live
from kyro_api.settings import get_settings
from kyro_api.topic_gaps import count_gaps

from kyro_worker.app import app

log = structlog.stdlib.get_logger(__name__)


@contextmanager
def database() -> Iterator[psycopg.Connection[Any]]:
    url = get_settings().database_url.get_secret_value()
    with psycopg.connect(url, autocommit=True, connect_timeout=10) as connection:
        yield connection


@lru_cache
def engine(engine_id: str) -> Engine | None:
    """One per engine and process, so its questions share the circuit breaker."""
    return registry.build(engine_id, get_settings())


@lru_cache
def reader() -> Reader | None:
    settings = get_settings()
    key = settings.openai_api_key.get_secret_value()
    return Reader(OpenAI(key), settings.parser_model) if key else None


@lru_cache
def writer() -> Writer | None:
    settings = get_settings()
    key = settings.anthropic_api_key.get_secret_value()
    return Writer(key, settings.writer_model) if key else None


@lru_cache
def checker() -> Checker | None:
    settings = get_settings()
    key = settings.openai_api_key.get_secret_value()
    return Checker(OpenAI(key), settings.parser_model) if key else None


@app.task(name="kyro.ping")  # type: ignore[untyped-decorator]
def ping() -> str | None:
    """Prove that the queue and a worker are connected. Returns the correlation ID it ran under."""
    log.info("ping")
    return current_correlation_id()


@app.task(name=jobs.CRAWL, time_limit=900)  # type: ignore[untyped-decorator]
def crawl(crawl_id: str) -> None:
    with database() as connection:
        pipeline.crawl(connection, UUID(crawl_id), local_embedder)
        row = connection.execute(
            "select brand_id from crawls where id = %s and status in ('succeeded', 'partial') "
            "and exists (select from competitors where brand_id = crawls.brand_id)",
            (crawl_id,),
        ).fetchone()
        if row is not None:
            # New pages of the brand or a competitor change the topic gaps (FR-3.3).
            count_gaps(connection, row[0])
        own = connection.execute(
            "select brand_id from crawls where id = %s and competitor_id is null "
            "and status in ('succeeded', 'partial')",
            (crawl_id,),
        ).fetchone()
        if own is not None:
            # Facts the pages state, for the evidence list and the fact guard (FR-4.12).
            refresh_crawled_facts(connection, own[0])
            # Exported changes now on the page: "Applied detected" (FR-4.13, D-066).
            live.detect(connection, own[0])
            # Exported articles now on the site: "Applied detected" (FR-5.6).
            blog_live.detect(connection, own[0])
            # Downloaded Page Builder pages now on the site, by slug pattern (FR-6.8).
            page_live.detect(connection, own[0])
    if own is not None:
        # New pages: diagnose them again and update the tasks (FR-4.10, FR-4.13).
        diagnose.delay(str(own[0]))


@app.task(name=jobs.DIAGNOSE, time_limit=300)  # type: ignore[untyped-decorator]
def diagnose(brand_id: str) -> int:
    """Stages 1 to 4 of Improve Pages on stored pages and answers. No paid call (BR-32)."""
    with database() as connection:
        return diagnose_brand(connection, UUID(brand_id), local_embedder)


@app.task(name=jobs.GENERATE, time_limit=900)  # type: ignore[untyped-decorator]
def generate_edits(job_id: str) -> str:
    """Stages 5 to 8 for one paid rewrite (D-062). Without the key the job fails and its credits
    are released; the API refuses new rewrites in that case."""
    found = writer()
    settings = get_settings()
    with database() as connection:
        if found is None:
            generation.not_queued(connection, UUID(job_id), "writer_unavailable")
            page_generation.release_stuck(connection)
            return "failed"
        guard = SpendGuard(connection, settings.spend_cap_total_usd, settings.spend_cap_user_usd)
        return generation.run(
            connection, UUID(job_id), writer=found, guard=guard, embed=local_embedder
        )


@app.task(name=jobs.GENERATE_ARTICLE, time_limit=900)  # type: ignore[untyped-decorator]
def generate_article(job_id: str) -> str:
    """One paid article or refresh (FR-5.2, D-086). Without the key the job fails and its
    credits are released; the API refuses new articles in that case."""
    found = writer()
    settings = get_settings()
    with database() as connection:
        if found is None:
            generation.not_queued(connection, UUID(job_id), "writer_unavailable")
            page_generation.release_stuck(connection)
            return "failed"
        guard = SpendGuard(connection, settings.spend_cap_total_usd, settings.spend_cap_user_usd)
        return blog_generation.run(connection, UUID(job_id), writer=found, guard=guard)


@app.task(name=jobs.CHECK_PAGE_BATCH, time_limit=300)  # type: ignore[untyped-decorator]
def check_page_batch(batch_id: str) -> str:
    """The free quality check of a Page Builder batch (FR-6.7, D-102)."""
    with database() as connection:
        return page_checks.run(
            connection, UUID(batch_id), embed=local_embedder(), settings=get_settings()
        )


@app.task(name=jobs.GENERATE_PAGES, time_limit=1800)  # type: ignore[untyped-decorator]
def generate_pages(job_id: str) -> str:
    """One paid Page Builder batch: up to 50 pages in calls of five (FR-6.4, D-101). Without the
    key the job fails and its credits are released; the API refuses new batches in that case."""
    found = writer()
    settings = get_settings()
    with database() as connection:
        if found is None:
            generation.not_queued(connection, UUID(job_id), "writer_unavailable")
            page_generation.release_stuck(connection)
            return "failed"
        guard = SpendGuard(connection, settings.spend_cap_total_usd, settings.spend_cap_user_usd)
        return page_generation.run(
            connection, UUID(job_id), writer=found, guard=guard, embed=local_embedder(),
            settings=settings,
        )  # fmt: skip


@app.task(name=jobs.DIAGNOSE_MEASURED, time_limit=120)  # type: ignore[untyped-decorator]
def diagnose_measured() -> int:
    """Brands with new answers since their last diagnosis: lost questions may have changed."""
    with database() as connection:
        brands = measured_since_diagnosis(connection)
    for brand in brands:
        diagnose.delay(str(brand))
    return len(brands)


@app.task(name=jobs.TOPIC_GAPS, time_limit=300)  # type: ignore[untyped-decorator]
def topic_gaps(brand_id: str) -> int:
    """Counts the topic gaps again from the stored pages, after a refresh or a removal."""
    with database() as connection:
        return count_gaps(connection, UUID(brand_id))


@app.task(name=jobs.READINESS, time_limit=300)  # type: ignore[untyped-decorator]
def readiness(brand_id: str) -> None:
    with database() as connection:
        pipeline.readiness(connection, UUID(brand_id), local_embedder)


@app.task(name=jobs.MEASURE, time_limit=900)  # type: ignore[untyped-decorator]
def measure(run_id: str) -> None:
    settings = get_settings()
    with database() as connection:
        row = connection.execute(
            "select brand_id, engine, week from probe_runs where id = %s", (run_id,)
        ).fetchone()
        if row is None:
            return
        guard = SpendGuard(connection, settings.spend_cap_total_usd, settings.spend_cap_user_usd)
        measure_one(connection, UUID(run_id), engine(row[1]), reader(), guard)
        score_week(connection, *row)
        # A week is counted once it has ended; the first answer of a new week counts the last.
        for week in (row[2] - timedelta(weeks=1), row[2]):
            snapshot_week(connection, row[0], week)
        rerun = plan_rerun(connection, UUID(run_id))
    if rerun is not None:
        measure.delay(str(rerun))
    check_accuracy.delay(run_id)


@app.task(name=jobs.SHARE_OF_VOICE, time_limit=300)  # type: ignore[untyped-decorator]
def share_of_voice(brand_id: str) -> int:
    """Counts the recent weeks again after the tracked competitors change (FR-3.2, D-055). A
    competitor's history comes from the stored answers, so it starts at once."""
    with database() as connection:
        brand = UUID(brand_id)
        return sum(
            snapshot_week(connection, brand, week) for week in recent_weeks(connection, brand)
        )


@app.task(name=jobs.CATCH_UP_SHARE_OF_VOICE, time_limit=600)  # type: ignore[untyped-decorator]
def catch_up_share_of_voice() -> int:
    """Counts ended weeks that no later answer counted. Safe to run often."""
    with database() as connection:
        return sum(
            snapshot_week(connection, brand, week) for brand, week in unsnapshotted(connection)
        )


@app.task(name=jobs.COMPUTE_VERDICTS, time_limit=600)  # type: ignore[untyped-decorator]
def compute_verdicts() -> int:
    """The held-out verdicts of each brand's last ended week, once it has ended (FR-8.8)."""
    written = 0
    with database() as connection:
        for brand, week in outcomes.due(connection):
            # One brand that fails must not hold back every other brand's verdicts.
            try:
                written += outcomes.compute_week(connection, brand, week)
            except Exception:
                log.exception("verdicts_failed", brand_id=str(brand), week=week.isoformat())
        # Published articles, observed with their target questions (FR-5.6). Their own list: a
        # brand may publish articles and have no Improve change in a test window.
        for brand in blog_live.to_verify(connection):
            try:
                blog_live.verify(connection, brand)
            except Exception:
                log.exception("article_verify_failed", brand_id=str(brand))
        # Page Builder patterns marked Done, observed on their prompts (FR-6.8, BR-45).
        for brand in page_live.to_verify(connection):
            try:
                page_live.verify(connection, brand)
            except Exception:
                log.exception("pattern_verify_failed", brand_id=str(brand))
        # Off-Site actions marked Done, observed in later answers (FR-7.5, BR-34).
        for brand in offsite_progress.to_verify(connection):
            try:
                offsite_progress.verify(connection, brand)
            except Exception:
                log.exception("offsite_verify_failed", brand_id=str(brand))
    return written


@app.task(name=jobs.CHECK_ACCURACY, time_limit=600)  # type: ignore[untyped-decorator]
def check_accuracy(run_id: str) -> int:
    """FR-2.13: the claims of an answer that names the business, judged against its site. Does
    nothing for other answers, or without the parser's key."""
    found = checker()
    if found is None:
        return 0
    settings = get_settings()
    with database() as connection:
        guard = SpendGuard(connection, settings.spend_cap_total_usd, settings.spend_cap_user_usd)
        return check_claims(connection, UUID(run_id), found, local_embedder(), guard)


@app.task(name=jobs.PLAN_MEASUREMENTS, time_limit=600)  # type: ignore[untyped-decorator]
def plan_measurements() -> int:
    """The weekly questions that are due today in each user's time zone (FR-2.8). Safe to run
    often: a question is sent once per engine and week."""
    with database() as connection:
        runs = plan_due(connection, get_settings())
    for run in runs:
        measure.delay(str(run))
    if runs:
        log.info("measurements_planned", count=len(runs))
    return len(runs)


@app.task(name=jobs.RELEASE_CREDITS, time_limit=120)  # type: ignore[untyped-decorator]
def release_expired_credits() -> int:
    """Frees credits held by generations that never finished (FR-10.7). Safe to run often."""
    with database() as connection:
        released = credits.release_expired(connection)
        generation.fail_abandoned(connection)
        page_generation.release_stuck(connection)
    if released:
        log.warning("credits_released_after_expiry", count=released)
    return released


@app.task(name=jobs.SETTLE_CALLS, time_limit=120)  # type: ignore[untyped-decorator]
def settle_abandoned() -> int:
    """Ends paid calls left "running" by a worker that died, keeping their highest cost (D-035)."""
    with database() as connection:
        return settle_abandoned_calls(connection)


@lru_cache
def google() -> Google | None:
    return google_store.google_for(get_settings())


@app.task(name=jobs.IMPORT_GOOGLE, time_limit=900)  # type: ignore[untyped-decorator]
def import_google(brand_id: str) -> int:
    """FR-8.9: the brand's GA4 and Search Console data up to yesterday. Idempotent (D-052)."""
    found = google()
    if found is None:
        return 0
    with database() as connection:
        return import_brand(connection, found, UUID(brand_id), get_settings())


@app.task(name=jobs.PLAN_GOOGLE_IMPORTS, time_limit=120)  # type: ignore[untyped-decorator]
def plan_google_imports() -> int:
    """Once a day per connection, and once an hour at most after a failure (D-052)."""
    if google() is None:
        return 0
    with database() as connection:
        brands = due_brands(connection)
    for brand_id in brands:
        import_google.delay(str(brand_id))
    if brands:
        log.info("google_imports_planned", count=len(brands))
    return len(brands)


@app.task(name=jobs.SWEEP_SUBSCRIPTIONS, time_limit=600)  # type: ignore[untyped-decorator]
def sweep_subscriptions() -> int:
    """Ends trials, cancelled periods and grace periods that are over, and pauses what the account's
    new plan does not include (BR-48, BR-52, Algorithm 15). Idempotent; no paid call."""
    with database() as connection:
        return billing_plans.sweep(connection)


@app.task(name=jobs.SEND_EMAILS, time_limit=300)  # type: ignore[untyped-decorator]
def send_emails() -> int:
    """D-079: sends queued billing emails through Resend. Without RESEND_API_KEY and EMAIL_FROM
    nothing is sent; rows older than 3 days are then dropped as suppressed."""
    settings = get_settings()
    sender = mail.Resend(settings) if mail.configured(settings) else None
    with database() as connection:
        return mail.deliver(connection, sender, settings)


@app.task(name=jobs.QUEUE_RENEWAL_REMINDERS, time_limit=300)  # type: ignore[untyped-decorator]
def queue_renewal_reminders() -> int:
    """FR-10.18: yearly Stripe plans and prepaid PKR periods, 7 days before they end."""
    with database() as connection:
        return mail.queue_renewal_reminders(connection)


@app.task(name=jobs.QUEUE_WEEKLY_EMAILS, time_limit=300)  # type: ignore[untyped-decorator]
def queue_weekly_emails() -> int:
    """FR-8.2: hourly. Queues each brand's weekly email once, after Monday 08:00 local time.
    Nothing is queued without EMAIL_TOKEN_KEY (no unsubscribe link). No paid call."""
    with database() as connection:
        return weekly.queue_weekly(connection, get_settings())


@app.task(name=jobs.APPLY_RETENTION, time_limit=1800)  # type: ignore[untyped-decorator]
def apply_retention() -> int:
    """FR-10.20, BR-49: daily. Deletes measurement history past the plan's limit only when
    RETENTION_DELETE_ENABLED is on (Q-018); otherwise counts and logs. No paid call."""
    with database() as connection:
        swept = retention.run(connection, delete=get_settings().retention_delete_enabled)
        return sum(swept.rows.values())


@lru_cache
def keyword_provider() -> DataForSEO | None:
    """None while DataForSEO is switched off or has no login: nothing is fetched (D-094)."""
    settings = get_settings()
    if not settings.dataforseo_enabled or not settings.dataforseo_login:
        return None
    return DataForSEO(
        settings.dataforseo_login,
        settings.dataforseo_password.get_secret_value(),
        rows=settings.dataforseo_rows,
    )


@app.task(name=jobs.PLAN_KEYWORD_FETCHES, time_limit=120)  # type: ignore[untyped-decorator]
def plan_keyword_fetches() -> int:
    """Hourly: brands with a domain whose keyword rows are older than 7 days (FR-3.6)."""
    if keyword_provider() is None:
        return 0
    with database() as connection:
        brands = keyword_store.due_brands(connection)
    for brand in brands:
        fetch_keywords.delay(str(brand))
    return len(brands)


@app.task(name=jobs.FETCH_KEYWORDS, time_limit=600)  # type: ignore[untyped-decorator]
def fetch_keywords(brand_id: str) -> int:
    provider = keyword_provider()
    if provider is None:
        return 0
    settings = get_settings()
    with database() as connection:
        guard = SpendGuard(connection, settings.spend_cap_total_usd, settings.spend_cap_user_usd)
        return keyword_store.fetch_brand(connection, provider, guard, UUID(brand_id))


@app.task(name=jobs.PLAN_SITEMAP_CHECKS, time_limit=120)  # type: ignore[untyped-decorator]
def plan_sitemap_checks() -> int:
    """Hourly: brands with a competitor whose sitemap was not read in the last 20 hours."""
    with database() as connection:
        brands = new_pages.due_brands(connection, datetime.now(UTC))
    for brand in brands:
        check_sitemaps.delay(str(brand))
    return len(brands)


@app.task(name=jobs.CHECK_SITEMAPS, time_limit=600)  # type: ignore[untyped-decorator]
def check_sitemaps(brand_id: str) -> int:
    with database() as connection:
        return new_pages.check_brand(connection, Fetcher(), UUID(brand_id))


@app.task(name=jobs.QUEUE_ALERTS, time_limit=600)  # type: ignore[untyped-decorator]
def queue_alerts() -> int:
    """Hourly: real score changes (FR-2.5), usage near a monthly limit (D-098) and the monthly
    report (D-122)."""
    if not get_settings().email_token_key.get_secret_value():
        return 0  # No unsubscribe link can be made: queue nothing (D-083).
    with database() as connection:
        return (
            alerts.queue_score_alerts(connection)
            + alerts.queue_usage_alerts(connection)
            + monthly.queue_monthly(connection)
        )
