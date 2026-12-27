"""The weekly schedule and the re-run rule in a real database (FR-2.8, Algorithm 4, D-044)."""

from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest
from kyro_api.measure.schedule import plan_due, plan_rerun
from kyro_api.measure.stats import day_of
from kyro_api.settings import Settings
from pydantic import SecretStr
from seed import create_user, insert

Connection = psycopg.Connection[Any]
# A Sunday in Karachi (UTC+5): every weekday of the week has passed there.
SUNDAY = datetime(2026, 12, 20, 12, tzinfo=UTC)
WEEK = date(2026, 12, 14)
KEYS = Settings(
    _env_file=None,
    parser_model="gpt-6-luna",
    openai_api_key=SecretStr("not-a-real-key"),
    gemini_api_key=SecretStr("not-a-real-key"),
)


@pytest.fixture
def committed(database_url: str) -> Iterator[Connection]:
    with psycopg.connect(database_url, autocommit=True) as connection:
        yield connection
        connection.execute("delete from auth.users where email like '%@example.test'")


def brand(
    connection: Connection, *, plan: str | None = "starter", tz: str = "Asia/Karachi"
) -> UUID:
    user = create_user(connection)
    connection.execute("update profiles set timezone = %s where id = %s", (tz, user))
    if plan:
        now = datetime.now(UTC)
        insert(
            connection, "subscriptions", user_id=user, plan_id=plan, status="trialing",
            trial_end=now + timedelta(days=14), current_period_start=now,
            current_period_end=now + timedelta(days=30),
        )  # fmt: skip
    return insert(
        connection, "brands", user_id=user, domain="shop.example", name="Shop", city="Karachi",
        country="PK", status="active",
    )  # fmt: skip


def questions(connection: Connection, brand_id: UUID, count: int) -> list[UUID]:
    created = []
    for _ in range(count):
        text = f"q{uuid4().hex}"
        prompt = insert(
            connection, "prompts", brand_id=brand_id, text=text, normalized_text=text,
            is_branded=False, source="suggested", status="active", activated_at=datetime.now(UTC),
        )  # fmt: skip
        created.append(prompt)
    return created


def runs(connection: Connection, brand_id: UUID) -> list[tuple[UUID, str, date, int]]:
    return connection.execute(
        "select prompt_id, engine, week, run_no from probe_runs where brand_id = %s "
        "order by prompt_id, engine",
        (brand_id,),
    ).fetchall()


def test_each_question_once_a_week_on_each_usable_engine(committed: Connection) -> None:
    shop = brand(committed)
    prompts = questions(committed, shop, 3)
    created = plan_due(committed, KEYS, SUNDAY)
    # Starter has ChatGPT, Gemini and Perplexity; Perplexity has no key here.
    expected = sorted((p, e, WEEK, 1) for p in prompts for e in ("chatgpt", "gemini"))
    assert runs(committed, shop) == expected
    assert len(created) == 6
    # Every hour again: nothing more.
    assert plan_due(committed, KEYS, SUNDAY + timedelta(hours=1)) == []


def test_a_question_waits_for_its_weekday(committed: Connection) -> None:
    shop = brand(committed)
    prompts = questions(committed, shop, 30)
    monday = datetime(2026, 12, 14, 12, tzinfo=UTC)
    plan_due(committed, KEYS, monday)
    asked = {prompt for prompt, *_ in runs(committed, shop)}
    assert asked == {p for p in prompts if day_of(p) == 0}
    # On Wednesday the days that passed are caught up, and nothing is asked twice.
    plan_due(committed, KEYS, monday + timedelta(days=2))
    asked = [prompt for prompt, *_ in runs(committed, shop)]
    assert sorted(set(asked)) == sorted(p for p in prompts if day_of(p) <= 2)
    assert len(asked) == 2 * len(set(asked))


def test_the_weekday_is_the_users(committed: Connection) -> None:
    """Sunday 22:00 UTC is already Monday in Karachi: a new week starts there."""
    shop = brand(committed)
    # Question IDs are random: add questions until one falls on Monday, so the test never flakes.
    while not any(day_of(p) == 0 for p in questions(committed, shop, 1)):
        pass
    plan_due(committed, KEYS, datetime(2026, 12, 20, 22, tzinfo=UTC))
    assert {week for _, _, week, _ in runs(committed, shop)} == {date(2026, 12, 21)}


def test_free_and_paused_are_not_asked_weekly(committed: Connection) -> None:
    free = brand(committed, plan=None)
    questions(committed, free, 3)
    paused = brand(committed)
    (prompt,) = questions(committed, paused, 1)
    committed.execute(
        "update prompts set status = 'paused', pause_reason = 'plan_limit' where id = %s",
        (prompt,),
    )
    plan_due(committed, KEYS, SUNDAY)
    assert runs(committed, free) == []
    assert runs(committed, paused) == []


def test_without_keys_nothing_is_asked(committed: Connection) -> None:
    shop = brand(committed)
    questions(committed, shop, 2)
    assert plan_due(committed, Settings(_env_file=None), SUNDAY) == []


def answered(
    connection: Connection,
    brand_id: UUID,
    prompt: UUID,
    week: date,
    *,
    named: bool,
    run_no: int = 1,
) -> UUID:
    run = insert(
        connection, "probe_runs", brand_id=brand_id, prompt_id=prompt, engine="chatgpt",
        week=week, run_no=run_no, status="succeeded", answer_text="An answer.", model_id="m-1",
        answered_at=datetime.now(UTC), parsed_at=datetime.now(UTC), parser_version="v",
    )  # fmt: skip
    if named:
        insert(
            connection, "mentions", brand_id=brand_id, run_id=run, name="Shop", is_own=True,
            rank=1, sentiment="neutral",
        )  # fmt: skip
    return run


def test_a_flip_gets_one_rerun(committed: Connection) -> None:
    shop = brand(committed)
    (prompt,) = questions(committed, shop, 1)
    for weeks_ago in (3, 2, 1):
        answered(committed, shop, prompt, WEEK - timedelta(weeks=weeks_ago), named=True)
    now = answered(committed, shop, prompt, WEEK, named=False)
    rerun = plan_rerun(committed, now, SUNDAY)
    assert rerun is not None
    assert committed.execute(
        "select week, run_no, status from probe_runs where id = %s", (rerun,)
    ).fetchone() == (WEEK, 2, "queued")
    assert plan_rerun(committed, now, SUNDAY) is None  # Once.


def test_a_settled_question_gets_no_rerun(committed: Connection) -> None:
    shop = brand(committed)
    (prompt,) = questions(committed, shop, 1)
    for weeks_ago in (3, 2, 1):
        answered(committed, shop, prompt, WEEK - timedelta(weeks=weeks_ago), named=False)
    assert (
        plan_rerun(committed, answered(committed, shop, prompt, WEEK, named=False), SUNDAY) is None
    )


def test_a_rerun_does_not_feed_the_rule(committed: Connection) -> None:
    """Earlier re-runs are not history: last week's re-run named the brand, its first run did not,
    so this week's "not named" is no flip (D-044)."""
    shop = brand(committed)
    (prompt,) = questions(committed, shop, 1)
    for weeks_ago in (3, 2, 1):
        answered(committed, shop, prompt, WEEK - timedelta(weeks=weeks_ago), named=False)
    answered(committed, shop, prompt, WEEK - timedelta(weeks=1), named=True, run_no=2)
    assert (
        plan_rerun(committed, answered(committed, shop, prompt, WEEK, named=False), SUNDAY) is None
    )


def test_no_rerun_on_free_or_for_a_rerun(committed: Connection) -> None:
    free = brand(committed, plan=None)
    (prompt,) = questions(committed, free, 1)
    answered(committed, free, prompt, WEEK - timedelta(weeks=1), named=True)
    assert (
        plan_rerun(committed, answered(committed, free, prompt, WEEK, named=False), SUNDAY) is None
    )

    shop = brand(committed)
    (prompt,) = questions(committed, shop, 1)
    answered(committed, shop, prompt, WEEK - timedelta(weeks=1), named=True)
    answered(committed, shop, prompt, WEEK, named=False)
    second = answered(committed, shop, prompt, WEEK, named=True, run_no=2)
    assert plan_rerun(committed, second, SUNDAY) is None


def test_a_lost_send_is_sent_again(committed: Connection) -> None:
    """Found by the independent review: a run inserted while the queue was down was never sent."""
    shop = brand(committed)
    questions(committed, shop, 1)
    (lost, *_) = plan_due(committed, KEYS, SUNDAY)
    assert plan_due(committed, KEYS, SUNDAY) == []  # Just sent: not again.
    committed.execute(
        "update probe_runs set queued_at = now() - interval '1 hour' where id = %s", (lost,)
    )
    assert plan_due(committed, KEYS, SUNDAY) == [lost]
    assert plan_due(committed, KEYS, SUNDAY) == []

    # A spot-check run whose send was lost too: it counted against the plan (review of #41).
    (week, prompt) = committed.execute(
        "select week, prompt_id from probe_runs where id = %s", (lost,)
    ).fetchone()  # type: ignore[misc]
    (check,) = committed.execute(
        "insert into spot_checks (brand_id, prompt_ids, engines, idempotency_key) "
        "values (%s, %s, '{chatgpt}', 'lost-spot-check') returning id",
        (shop, [prompt]),
    ).fetchone()  # type: ignore[misc]
    (spot,) = committed.execute(
        "insert into probe_runs (brand_id, prompt_id, engine, week, spot_check_id, queued_at) "
        "values (%s, %s, 'chatgpt', %s, %s, now() - interval '1 hour') returning id",
        (shop, prompt, week, check),
    ).fetchone()  # type: ignore[misc]
    assert plan_due(committed, KEYS, SUNDAY) == [spot]


def test_no_rerun_for_an_old_week_a_paused_question_or_a_dropped_engine(
    committed: Connection,
) -> None:
    shop = brand(committed)
    (prompt,) = questions(committed, shop, 1)
    before = WEEK - timedelta(weeks=2)
    answered(committed, shop, prompt, before - timedelta(weeks=1), named=True)
    old = answered(committed, shop, prompt, before, named=False)
    assert plan_rerun(committed, old, SUNDAY) is None  # A flip, but two weeks ago.

    now = answered(committed, shop, prompt, WEEK, named=True)
    committed.execute(
        "update prompts set status = 'paused', pause_reason = 'user' where id = %s", (prompt,)
    )
    assert plan_rerun(committed, now, SUNDAY) is None
    committed.execute(
        "update prompts set status = 'active', pause_reason = null where id = %s", (prompt,)
    )
    committed.execute("update probe_runs set engine = 'claude' where id = %s", (now,))
    assert plan_rerun(committed, now, SUNDAY) is None  # Claude is not in Starter.


def test_nothing_is_asked_that_nobody_could_read(committed: Connection) -> None:
    """The model that reads the answers belongs to a provider without a key (D-111)."""
    shop = brand(committed)
    questions(committed, shop, 2)
    no_reader = KEYS.model_copy(update={"parser_model": "claude-haiku-5-5"})
    assert plan_due(committed, no_reader, SUNDAY) == []
    assert runs(committed, shop) == []
