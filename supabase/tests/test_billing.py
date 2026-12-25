from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest
from psycopg import errors
from seed import Account, insert

Connection = psycopg.Connection[Any]
NOW = datetime.now(UTC)
PERIOD = {"current_period_start": NOW, "current_period_end": NOW + timedelta(days=30)}


def test_one_current_subscription(connection: Connection, account: Account) -> None:
    paid = {
        "user_id": account.user_id,
        "plan_id": "pro",
        "provider": "stripe",
        "provider_subscription_id": "sub_1",
        "currency": "USD",
        "period": "month",
        "status": "active",
        **PERIOD,
    }
    with pytest.raises(errors.UniqueViolation), connection.transaction():
        insert(connection, "subscriptions", **paid)
    connection.execute("update subscriptions set status = 'ended'")
    insert(connection, "subscriptions", **paid)


def test_only_a_trial_has_no_provider(connection: Connection, account: Account) -> None:
    with pytest.raises(errors.CheckViolation), connection.transaction():
        connection.execute("update subscriptions set status = 'active'")
    connection.execute("update subscriptions set status = 'ended'")
    free = {"user_id": account.user_id, "plan_id": "agency", "status": "active", **PERIOD}
    with pytest.raises(errors.CheckViolation):
        insert(connection, "subscriptions", **free)


def test_one_trial_per_account(connection: Connection, account: Account) -> None:
    """BR-48."""
    connection.execute("update subscriptions set status = 'ended'")
    trial = {"user_id": account.user_id, "plan_id": "starter", "status": "trialing", **PERIOD}
    with pytest.raises(errors.UniqueViolation), connection.transaction():
        insert(connection, "subscriptions", **trial, trial_end=NOW)
    with pytest.raises(errors.CheckViolation):
        paid = {"provider": "stripe", "currency": "USD", "period": "month"}
        insert(connection, "subscriptions", **trial, **paid)


def test_a_trial_becomes_paid_and_can_fall_behind(connection: Connection, account: Account) -> None:
    connection.execute(
        "update subscriptions set status = 'active', provider = 'safepay', currency = 'PKR', "
        "period = 'month'"
    )
    with pytest.raises(errors.CheckViolation), connection.transaction():
        connection.execute("update subscriptions set status = 'past_due'")
    connection.execute("update subscriptions set status = 'past_due', past_due_since = now()")
    with pytest.raises(errors.CheckViolation), connection.transaction():
        connection.execute("update subscriptions set status = 'active'")
    connection.execute("update subscriptions set status = 'ended'")


def test_a_webhook_event_is_stored_once(connection: Connection) -> None:
    event = "insert into webhook_events (provider, event_id, type) values (%s, 'evt_1', 'paid')"
    again = event + " on conflict do nothing"
    assert connection.execute(event, ("stripe",)).rowcount == 1
    assert connection.execute(again, ("stripe",)).rowcount == 0
    assert connection.execute(again, ("safepay",)).rowcount == 1


def test_costs_stay_in_the_records_after_the_account_is_deleted(
    connection: Connection, account: Account
) -> None:
    insert(
        connection,
        "llm_calls",
        user_id=account.user_id,
        brand_id=account.brand_id,
        provider="example",
        model_id="example-1",
        purpose="parse",
        cost_usd="0.000123",
        status="succeeded",
    )
    connection.execute("delete from auth.users where id = %s", (account.user_id,))
    assert connection.execute(
        "select user_id, brand_id, cost_usd::text from llm_calls where provider = 'example'"
    ).fetchone() == (None, None, "0.000123")


def test_one_spend_counter_a_day(connection: Connection) -> None:
    connection.execute("insert into spend_counters (day) values ('2000-01-01')")
    with pytest.raises(errors.UniqueViolation):
        connection.execute("insert into spend_counters (day) values ('2000-01-01')")
