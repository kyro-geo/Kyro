"""Spend caps, alerts, a paused provider and abandoned calls (BR-30, FR-10.8, NF-14, D-035)."""

from collections.abc import Callable, Iterator
from decimal import Decimal
from typing import Any

import psycopg
import pytest
from kyro_api.measure.openai import ProviderError, Usage
from kyro_api.measure.spend import (
    PAUSE_AFTER,
    Payer,
    ProviderPausedError,
    SpendCapReachedError,
    SpendGuard,
    raise_alert,
    settle_abandoned_calls,
)
from seed import create_user, insert
from test_measure import DAY, guard

Connection = psycopg.Connection[Any]
COST = Decimal("0.01")


@pytest.fixture
def committed(database_url: str) -> Iterator[Connection]:
    with psycopg.connect(database_url, autocommit=True) as connection:
        for table in ("spend_counters", "llm_calls", "ops_alerts"):
            connection.execute(f"delete from {table}")  # noqa: S608 - fixed names
        yield connection
        for table in ("spend_counters", "llm_calls", "ops_alerts"):
            connection.execute(f"delete from {table}")  # noqa: S608
        connection.execute("delete from auth.users where email like '%@example.test'")


@pytest.fixture
def payer(committed: Connection) -> Payer:
    user = create_user(committed)
    return Payer(user, insert(committed, "brands", user_id=user, domain="shop.example"))


def pay(
    spender: SpendGuard,
    payer: Payer,
    call: Callable[[], Usage],
    highest: str = "0.1",
    provider: str = "openai",
) -> Usage:
    return spender.paid(
        call, usage_of=lambda usage: usage, payer=payer, purpose="probe", provider=provider,
        model="m", highest_cost=Decimal(highest),
    )  # fmt: skip


def fail(code: str = "provider_error") -> Callable[[], Usage]:
    def call() -> Usage:
        raise ProviderError(code, maybe_billed=True)

    return call


def alerts(connection: Connection) -> list[tuple[str, str, int]]:
    return connection.execute(
        "select kind, key, occurrences from ops_alerts where resolved_at is null order by kind, key"
    ).fetchall()


def test_every_call_is_logged_with_its_cost(committed: Connection, payer: Payer) -> None:
    """NF-14: 100% of calls are in llm_calls, the failed ones too."""
    pay(guard(committed), payer, lambda: Usage("m", 10, 0, 5, 1, COST))
    with pytest.raises(ProviderError):
        pay(guard(committed), payer, fail("provider_refused_request"))
    rows = committed.execute(
        "select status, cost_usd, model_id from llm_calls order by 1"
    ).fetchall()
    # The refusal may have been billed, so it keeps the highest cost (D-030).
    assert rows == [("failed", Decimal("0.1"), "m"), ("succeeded", COST, "m")]


def test_a_cap_alerts_the_team_once_a_day(committed: Connection, payer: Payer) -> None:
    spender = guard(committed, total="0.15")
    pay(spender, payer, lambda: Usage("m", cost_usd=Decimal("0.1")))
    for _ in range(3):
        with pytest.raises(SpendCapReachedError):
            pay(spender, payer, lambda: Usage("m"))
    assert ("spend_cap", f"total:{DAY.isoformat()}", 3) in alerts(committed)
    detail = committed.execute("select detail from ops_alerts where kind = 'spend_cap'").fetchone()
    assert detail == ({"day": DAY.isoformat(), "scope": "total"},)


def test_the_user_cap_alert_names_no_account(committed: Connection, payer: Payer) -> None:
    with pytest.raises(SpendCapReachedError):
        pay(guard(committed, user="0.05"), payer, lambda: Usage("m"))
    [(text,)] = committed.execute("select message || detail::text from ops_alerts").fetchall()
    assert str(payer.user_id) not in text


def test_spend_near_the_cap_alerts(committed: Connection, payer: Payer) -> None:
    pay(guard(committed, total="1"), payer, lambda: Usage("m", cost_usd=Decimal("0.85")), "0.9")
    assert alerts(committed) == [("spend_near_cap", DAY.isoformat(), 1)]


def test_repeated_provider_failures_pause_every_worker(committed: Connection, payer: Payer) -> None:
    """Each failure may be billed: five in a row stop all calls to that provider for a while."""
    for _ in range(PAUSE_AFTER):
        with pytest.raises(ProviderError):
            pay(guard(committed), payer, fail())
    called: list[bool] = []
    with pytest.raises(ProviderPausedError):
        pay(guard(committed), payer, lambda: called.append(True) or Usage("m"))  # type: ignore[func-returns-value]
    assert called == []
    assert ("provider_paused", "openai", 1) in alerts(committed)
    # Another provider is not affected.
    pay(guard(committed), payer, lambda: Usage("m"), provider="anthropic")
    # Nothing was held or logged for the refused call.
    assert committed.execute("select count(*) from llm_calls").fetchone() == (PAUSE_AFTER + 1,)


def test_the_pause_ends_and_one_call_may_try(committed: Connection, payer: Payer) -> None:
    for _ in range(PAUSE_AFTER):
        with pytest.raises(ProviderError):
            pay(guard(committed), payer, fail())
    committed.execute("update llm_calls set created_at = created_at - interval '11 minutes'")
    pay(guard(committed), payer, lambda: Usage("m"))


def test_a_success_in_between_means_no_pause(committed: Connection, payer: Payer) -> None:
    for number in range(PAUSE_AFTER + 2):
        if number == 3:
            pay(guard(committed), payer, lambda: Usage("m"))
        else:
            with pytest.raises(ProviderError):
                pay(guard(committed), payer, fail())
    pay(guard(committed), payer, lambda: Usage("m"))


def test_failures_of_one_question_do_not_pause(committed: Connection, payer: Payer) -> None:
    for _ in range(PAUSE_AFTER + 1):
        with pytest.raises(ProviderError):
            pay(guard(committed), payer, fail("provider_refused_request"))
    pay(guard(committed), payer, lambda: Usage("m"))


def test_an_abandoned_call_is_ended_with_its_highest_cost(
    committed: Connection, payer: Payer
) -> None:
    """A worker that died between the call and the record left a call "running"."""
    spender = guard(committed)
    _, call = spender._reserve(payer, "probe", "openai", "m", Decimal("0.1"))
    assert settle_abandoned_calls(committed) == 0  # Too recent: it may still be working.
    committed.execute(
        "update llm_calls set created_at = %s::date + interval '1 hour' where id = %s", (DAY, call)
    )
    assert settle_abandoned_calls(committed) == 1
    assert committed.execute("select status, error_code from llm_calls").fetchall() == [
        ("failed", "abandoned")
    ]
    counters = committed.execute(
        "select reserved_usd, spent_usd from spend_counters where day = %s", (DAY,)
    ).fetchall()
    assert counters == [(0, Decimal("0.1"))] * 2
    assert alerts(committed)[0][0] == "abandoned_calls"
    # The worker comes back after all: it changes nothing more.
    spender._record(DAY, call, payer, Usage("m", cost_usd=COST), Decimal("0.1"), None, 5)
    counters = committed.execute(
        "select reserved_usd, spent_usd from spend_counters where day = %s", (DAY,)
    ).fetchall()
    assert counters == [(0, Decimal("0.1"))] * 2


def test_an_abandoned_call_is_settled_on_the_day_that_holds_its_money(
    committed: Connection, payer: Payer
) -> None:
    """The guard's day and the row's own date differ (midnight, or clocks that disagree)."""
    _, call = guard(committed)._reserve(payer, "probe", "openai", "m", Decimal("0.1"))
    committed.execute(
        "update llm_calls set created_at = %s::date - interval '1 minute' where id = %s",
        (DAY, call),
    )
    assert settle_abandoned_calls(committed) == 1
    counters = committed.execute(
        "select day, reserved_usd, spent_usd from spend_counters order by user_id nulls first"
    ).fetchall()
    assert counters == [(DAY, 0, Decimal("0.1"))] * 2


def test_one_call_that_cannot_be_settled_never_stops_the_others(
    committed: Connection, payer: Payer
) -> None:
    spender = guard(committed)
    _, broken = spender._reserve(payer, "probe", "openai", "m", Decimal("0.1"))
    _, fine = spender._reserve(payer, "probe", "openai", "m", Decimal("0.1"))
    committed.execute(
        "update llm_calls set created_at = now() - interval '2 hours', "
        "spend_day = case when id = %s then %s::date - 3 else spend_day end",
        (broken, DAY),
    )
    assert settle_abandoned_calls(committed) == 1
    states = dict(committed.execute("select id, status from llm_calls").fetchall())
    assert (states[broken], states[fine]) == ("running", "failed")
    assert ("abandoned_call_unsettled", str(broken), 1) in alerts(committed)


def test_a_local_open_circuit_neither_counts_nor_ends_a_pause(
    committed: Connection, payer: Payer
) -> None:
    for number in range(PAUSE_AFTER + 1):
        with pytest.raises(ProviderError):
            pay(guard(committed), payer, fail("circuit_open" if number == 3 else "provider_error"))
    with pytest.raises(ProviderPausedError):
        pay(guard(committed), payer, lambda: Usage("m"))


def test_a_success_closes_the_pause_alert(committed: Connection, payer: Payer) -> None:
    for _ in range(PAUSE_AFTER):
        with pytest.raises(ProviderError):
            pay(guard(committed), payer, fail())
    with pytest.raises(ProviderPausedError):
        pay(guard(committed), payer, lambda: Usage("m"))
    committed.execute("update llm_calls set created_at = created_at - interval '11 minutes'")
    pay(guard(committed), payer, lambda: Usage("m"))
    assert ("provider_paused", "openai", 1) not in alerts(committed)


def test_a_failed_alert_never_hides_the_result(committed: Connection, payer: Payer) -> None:
    raise_alert(committed, "Not A Valid Kind", "", "x")
    assert alerts(committed) == []


@pytest.mark.parametrize("role", ["kyro_user", "anon", "authenticated"])
def test_customers_cannot_see_alerts(database_url: str, role: str) -> None:
    with psycopg.connect(database_url) as connection:
        connection.execute(f"set role {role}")
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            connection.execute("select * from ops_alerts")
        connection.rollback()
        connection.execute(f"set role {role}")
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            connection.execute("select private.raise_alert('x', '', 'y')")
