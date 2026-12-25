"""Made-up rows for two accounts: at least one row in every table that customers can reach."""

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import psycopg
from kyro_api.terms import TERMS_VERSION
from psycopg.types.json import Jsonb


@dataclass(frozen=True)
class Account:
    user_id: UUID
    brand_id: UUID


def insert(connection: psycopg.Connection[Any], table: str, **values: object) -> UUID:
    """Insert a row and return its first column, which is the ID in most tables."""
    query = psycopg.sql.SQL("insert into public.{} ({}) values ({}) returning *").format(
        psycopg.sql.Identifier(table),
        psycopg.sql.SQL(", ").join(map(psycopg.sql.Identifier, values)),
        psycopg.sql.SQL(", ").join(psycopg.sql.Placeholder() * len(values)),
    )
    row = connection.execute(query, list(values.values())).fetchone()
    assert row is not None
    identifier: UUID = row[0]
    return identifier


def create_user(connection: psycopg.Connection[Any], **metadata: str) -> UUID:
    """An account from the sign-up form, which sends the accepted terms (D-113)."""
    user_id = uuid4()
    connection.execute(
        "insert into auth.users (id, email, raw_user_meta_data) values (%s, %s, %s)",
        (
            user_id,
            f"{user_id}@example.test",
            Jsonb(metadata or {"terms_version": TERMS_VERSION}),
        ),
    )
    return user_id


def seed_account(connection: psycopg.Connection[Any], label: str) -> Account:
    """Both accounts use the same site, so nothing but ownership tells their rows apart."""
    user_id = create_user(connection)
    brand = insert(connection, "brands", user_id=user_id, domain="shop.example")
    competitor = insert(connection, "competitors", brand_id=brand, domain="rival.example")
    insert(connection, "competitor_rejections", brand_id=brand, name_key=f"directory {label}")
    insert(
        connection,
        "competitor_pages_seen",
        brand_id=brand,
        competitor_id=competitor,
        url=f"https://rival.example/{label}",
        baseline=False,
    )
    insert(
        connection, "sitemap_checks", brand_id=brand, competitor_id=competitor, status="succeeded"
    )
    crawl = insert(connection, "crawls", brand_id=brand, trigger="setup", page_limit=10)
    insert(
        connection,
        "crawls",
        brand_id=brand,
        competitor_id=competitor,
        trigger="setup",
        page_limit=10,
    )
    page = insert(
        connection,
        "pages",
        brand_id=brand,
        last_crawl_id=crawl,
        url="https://shop.example/",
        text=f"Text of account {label}",
    )
    insert(connection, "page_diagnostics", brand_id=brand, page_id=page, crawl_id=crawl)
    insert(
        connection,
        "readiness_reports",
        brand_id=brand,
        crawl_id=crawl,
        score=50,
        band="foundation",
        checks="[]",
        rubric_version="1",
    )
    passage = insert(
        connection,
        "passages",
        brand_id=brand,
        page_id=page,
        stable_id="p1",
        text="Open on Sundays",
        content_hash="h",
        embedding=str([0.1] * 384),
    )
    insert(
        connection,
        "topic_gaps",
        brand_id=brand,
        topic=f"Topic {label}",
        dedupe_key=f"topic:{label}",
        competitor_ids=[competitor],
        page_ids=[page],
        coverage="none",
    )
    insert(
        connection,
        "topic_gap_counts",
        brand_id=brand,
        status="counted",
        own_pages=1,
        competitor_pages=1,
        config_version="1",
    )
    seed_money(connection, user_id, brand)
    seed_measurement(connection, label, brand, competitor, passage)
    seed_content(connection, brand, page, passage)
    seed_google(connection, label, brand)
    ticket = insert(connection, "support_tickets", user_id=user_id, brand_id=brand, question="How?")
    insert(connection, "notification_preferences", user_id=user_id, weekly_email=False)
    insert(
        connection,
        "ticket_messages",
        user_id=user_id,
        ticket_id=ticket,
        author="team",
        body="Like this.",
    )
    return Account(user_id, brand)


def seed_money(connection: psycopg.Connection[Any], user_id: UUID, brand: UUID) -> None:
    now = datetime.now(UTC)
    month = {"current_period_start": now, "current_period_end": now + timedelta(days=30)}
    insert(
        connection,
        "subscriptions",
        user_id=user_id,
        plan_id="starter",
        status="trialing",
        trial_end=now + timedelta(days=14),
        **month,
    )
    insert(
        connection,
        "subscription_add_ons",
        user_id=user_id,
        add_on_id="questions_25",
        status="active",
        current_period_end=month["current_period_end"],
    )
    insert(
        connection,
        "billing_customers",
        user_id=user_id,
        provider="stripe",
        customer_id=f"cus_{user_id}",
    )
    insert(
        connection,
        "invoices",
        user_id=user_id,
        provider="stripe",
        provider_invoice_id=f"in_{user_id}",
        livemode=False,
        currency="USD",
        amount_minor=1900,
        status="paid",
        issued_at=now,
    )
    connection.execute(
        "select private.grant_credits(%s, 'monthly', 20, %s, %s, 'seed')",
        (user_id, month["current_period_start"] - timedelta(days=1), month["current_period_end"]),
    )
    connection.execute(
        "select private.reserve_credits(%s, %s, 'article', 1, 'seed')", (user_id, brand)
    )
    connection.execute(
        "select private.use_allowance(%s, 'scans', %s, %s, 1, 5, 'seed')",
        (user_id, str(brand), now.date()),
    )


def seed_measurement(
    connection: psycopg.Connection[Any], label: str, brand: UUID, competitor: UUID, passage: UUID
) -> None:
    now = datetime.now(UTC)
    week = now.date() - timedelta(days=now.weekday())
    question = f"best shop for account {label}"
    prompt = insert(
        connection,
        "prompts",
        brand_id=brand,
        text=question,
        normalized_text=question,
        is_branded=False,
        source="user",
        status="active",
        activated_at=now,
    )
    # Off in the migrations, until an engine's terms are checked (D-011).
    connection.execute("update engines set may_cache = true where id = 'chatgpt'")
    shared = insert(
        connection,
        "shared_answers",
        normalized_text=question,
        engine="chatgpt",
        model_id="example-1",
        language="en",
        week=week,
        run_no=1,
        answer_text="Rival is a good shop.",
        raw="{}",
        answered_at=now,
    )
    probe = {"brand_id": brand, "prompt_id": prompt, "engine": "chatgpt", "week": week}
    answered = {"status": "succeeded", "model_id": "example-1", "answered_at": now}
    run = insert(connection, "probe_runs", **probe, **answered, shared_answer_id=shared)
    spot_check = insert(
        connection,
        "spot_checks",
        brand_id=brand,
        prompt_ids=[prompt],
        engines=["chatgpt"],
        idempotency_key="seed",
    )
    insert(
        connection,
        "probe_runs",
        **probe,
        **answered,
        spot_check_id=spot_check,
        answer_text=f"Private answer of account {label}",
    )
    insert(
        connection,
        "mentions",
        brand_id=brand,
        run_id=run,
        name="Rival",
        competitor_id=competitor,
        rank=1,
        sentiment="promoted",
    )
    insert(
        connection,
        "citations",
        brand_id=brand,
        run_id=run,
        position=1,
        url="https://rival.example/",
        domain="rival.example",
    )
    insert(
        connection,
        "claims",
        brand_id=brand,
        run_id=run,
        claim_text="Closed on Sundays",
        type="hours",
        verdict="contradicted",
        evidence_passage_id=passage,
        evidence_quote="Open on Sundays",
        judged_at=now,
    )
    insert(
        connection,
        "prompt_coverage",
        brand_id=brand,
        prompt_id=prompt,
        passage_id=passage,
        similarity=0.5,
        lost=True,
    )
    insert(connection, "diagnosis_runs", brand_id=brand, lost_prompts=1, tasks=0,
           config_version="seed")  # fmt: skip
    insert(
        connection,
        "scores",
        brand_id=brand,
        engine="chatgpt",
        week=week,
        measured=0,
        ci_low=0,
        ci_high=79.35,
        runs=1,
        config_version="1",
    )
    insert(
        connection,
        "sov_snapshots",
        brand_id=brand,
        competitor_id=competitor,
        engine="chatgpt",
        week=week,
        k=1,
        n=1,
        questions=1,
        engines=["chatgpt"],
        answered_through=datetime.now(UTC),
        config_version="seed",
    )


def seed_content(
    connection: psycopg.Connection[Any], brand: UUID, page: UUID, passage: UUID
) -> None:
    task = insert(
        connection,
        "tasks",
        brand_id=brand,
        module="improve_pages",
        source="claim",
        title="State the opening hours",
        page_id=page,
        priority="high",
        why='["An assistant says the shop is closed on Sundays."]',
        dedupe_key="claim:hours",
    )
    insert(
        connection, "task_events", brand_id=brand, task_id=task, to_status="open", actor="system"
    )
    evidence = insert(
        connection,
        "evidence_items",
        brand_id=brand,
        source="crawled",
        text="Open on Sundays",
        passage_id=passage,
        url="https://shop.example/",
    )
    change_set = insert(connection, "change_sets", brand_id=brand, page_id=page)
    insert(connection, "holdout_groups", brand_id=brand, change_set_id=change_set, page_id=page,
           role="changed", prompt_ids=[])  # fmt: skip
    insert(connection, "verdicts", brand_id=brand, change_set_id=change_set, week=date(2026, 12, 7),
           snapshots=1, tests=1, evidence="before_after", verdict="too_early",
           reason="few_snapshots", changed_questions=0, changed_before_k=0, changed_before_n=0,
           changed_after_k=0, changed_after_n=0, level=0.95, engines=[], model_changed=False,
           method="test")  # fmt: skip
    reservation = connection.execute(
        "select id from credit_reservations where brand_id = %s", (brand,)
    ).fetchone()
    assert reservation is not None
    job = insert(
        connection,
        "opt_jobs",
        brand_id=brand,
        task_id=task,
        page_id=page,
        type="rewrite_section",
        reservation_id=reservation[0],
    )
    insert(
        connection,
        "edits",
        brand_id=brand,
        job_id=job,
        passage_id=passage,
        change_set_id=change_set,
        original="Open on Sundays",
        proposed="We are open on Sundays.",
        evidence_refs=[evidence],
        verdict="accepted",
    )
    insert(
        connection,
        "generated_content",
        brand_id=brand,
        job_id=job,
        change_set_id=change_set,
        kind="rewrite",
        body="We are open on Sundays.",
    )
    insert(
        connection,
        "drafts",
        brand_id=brand,
        task_id=task,
        kind="listing",
        body="A small shop.",
        source_key="directory.example",
        input_hash="seed",
        period_start="2026-12-01",
    )
    article = insert(
        connection, "article_drafts", brand_id=brand, task_id=task, job_id=job, mode="own"
    )
    insert(connection, "article_versions", brand_id=brand, draft_id=article, version=1,
           label="started")  # fmt: skip
    insert(connection, "github_connections", brand_id=brand, installation_id=7,
           repository="shop/site", repositories=["shop/site"])  # fmt: skip
    # The task above stands for the pattern: one task per account keeps the other tests simple.
    template = insert(connection, "pb_templates", brand_id=brand, task_id=task,
                      pattern="plumber in {city}", variables=["city"], body=Jsonb({}),
                      slug_pattern="plumber-in-{city}")  # fmt: skip
    batch = insert(connection, "pb_batches", brand_id=brand, template_id=template)
    row = insert(connection, "pb_rows", brand_id=brand, batch_id=batch, position=1,
                 data=Jsonb({"values": {"city": "Lahore"}}), validation="ok")  # fmt: skip
    insert(
        connection, "pb_pages", brand_id=brand, batch_id=batch, row_id=row, slug="plumber-in-lahore"
    )


def seed_google(connection: psycopg.Connection[Any], label: str, brand: UUID) -> None:
    day = datetime.now(UTC).date() - timedelta(days=3)
    insert(
        connection,
        "google_connections",
        brand_id=brand,
        provider="gsc",
        google_email=f"{label}@example.test",
        property="sc-domain:shop.example",
        status="active",
    )
    insert(connection, "gsc_daily", brand_id=brand, date=day, clicks=3, impressions=40)
    insert(
        connection,
        "gsc_countries",
        brand_id=brand,
        date=day,
        country="PAK",
        clicks=3,
        impressions=40,
    )
    insert(
        connection,
        "gsc_metrics",
        brand_id=brand,
        date=day,
        page="https://shop.example/",
        query=f"query of account {label}",
        clicks=3,
        impressions=40,
    )
    insert(
        connection,
        "keyword_fetches",
        brand_id=brand,
        provider="dataforseo",
        domain="shop.example",
        status="succeeded",
    )
    insert(
        connection,
        "keyword_ranks",
        brand_id=brand,
        domain="shop.example",
        keyword=f"keyword of account {label}",
        position=4,
    )
    insert(connection, "ga4_daily", brand_id=brand, date=day, sessions=12)
    insert(
        connection,
        "ga4_metrics",
        brand_id=brand,
        date=day,
        channel="AI Assistant",
        source="chatgpt.com",
        country="PK",
        sessions=2,
        ai_referral=True,
    )
    insert(
        connection,
        "google_tokens",
        brand_id=brand,
        ciphertext=bytes(40),
        key_id="test",
        scopes=["https://www.googleapis.com/auth/webmasters.readonly"],
    )
    insert(
        connection,
        "oauth_states",
        state_hash=bytes(31) + label.encode()[:1],
        user_id=connection.execute("select user_id from brands where id = %s", (brand,)).fetchone()[
            0
        ],  # type: ignore[index]
        brand_id=brand,
    )
