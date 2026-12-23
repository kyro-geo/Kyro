"""The export for evaluations 10 and 12 reads the right rows and hides every ID."""

import hashlib
from datetime import timedelta
from uuid import UUID

from conftest import Connection
from export_pilot import ACCOUNTS, CALLS, FIRST_VALUE
from seed import create_user, insert


def hashed(value: UUID) -> str:
    return hashlib.sha256(str(value).encode()).hexdigest()


def test_accounts_calls_and_first_value(connection: Connection) -> None:
    pro, free = create_user(connection), create_user(connection)
    connection.execute(
        "insert into subscriptions (user_id, plan_id, provider, provider_subscription_id, "
        "currency, period, status, current_period_start, current_period_end) values "
        "(%s, 'pro', 'stripe', 'sub_export_test', 'USD', 'month', 'active', now(), "
        "now() + interval '30 days')",
        (pro,),
    )
    for cost, status in (("0.010000", "succeeded"), ("0.020000", "failed")):
        connection.execute(
            "insert into llm_calls (user_id, provider, model_id, purpose, cost_usd, status) "
            "values (%s, 'openai', 'gpt-6-luna', 'probe', %s, %s)",
            (pro, cost, status),
        )
    connection.execute(
        "insert into llm_calls (user_id, provider, model_id, purpose, cost_usd, status, "
        "created_at) values (%s, 'openai', 'gpt-6-luna', 'probe', 1, 'succeeded', "
        "now() - interval '40 days')",
        (pro,),
    )
    brand = insert(connection, "brands", user_id=pro, domain="export.example")
    (entered,) = connection.execute("select created_at from brands where id = %s", (brand,))
    connection.execute(
        "insert into scores (brand_id, engine, week, measured, ci_low, ci_high, runs, mentions, "
        "model_id, config_version, computed_at) values (%s, null, date_trunc('week', now()), "
        "40, 20, 60, 10, 4, 'm', 'v', %s)",
        (brand, entered[0] + timedelta(minutes=7)),
    )

    accounts = {row[0]: row[1:] for row in connection.execute(ACCOUNTS)}
    assert accounts[hashed(pro)] == ("pro", "USD", "month", 4900)
    assert accounts[hashed(free)] == ("free", None, None, None)

    calls = [row for row in connection.execute(CALLS, (30,)) if row[0] == hashed(pro)]
    assert sorted((row[4], row[5]) for row in calls) == [
        ("failed", "0.020000"),
        ("succeeded", "0.010000"),
    ]  # The call of 40 days ago is outside the window.

    [first] = [row for row in connection.execute(FIRST_VALUE) if row[0] == hashed(brand)]
    assert first[3] - first[1] == timedelta(minutes=7)
    assert first[2] is None  # No readiness report yet.

    exported = repr(list(connection.execute(ACCOUNTS)))
    exported += repr(list(connection.execute(CALLS, (30,))))
    assert str(pro) not in exported and str(brand) not in exported
