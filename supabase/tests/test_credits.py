"""The credit service on the ledger: charge on delivery (FR-10.7, BR-12, BR-53, FT-24, FT-111).

Against a real database. The ledger's own rules are tested in test_ledger.py; these tests cover what
the API and jobs do with them: monthly grants, gates, 402 offers, single-flight generation, and
charging in the transaction that saves the result.
"""

import threading
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest
from fastapi import HTTPException
from kyro_api import credits
from kyro_api.credits import GenerationInProgressError, ReservationSettledError
from kyro_api.entitlements import load
from seed import create_user, insert

Connection = psycopg.Connection[Any]


class ProviderDownError(Exception):
    pass


@pytest.fixture
def db(database_url: str) -> Iterator[Connection]:
    with psycopg.connect(database_url, autocommit=True) as connection:
        yield connection
        connection.execute("delete from auth.users where email like '%@example.test'")


def account(
    db: Connection, plan: str | None = "starter", days_ago: int = 3, days: int = 31
) -> tuple[UUID, UUID]:
    user = create_user(db)
    if plan:
        now = datetime.now(UTC)
        insert(
            db, "subscriptions", user_id=user, plan_id=plan, status="active", provider="stripe",
            currency="USD", period="month", current_period_start=now - timedelta(days=days_ago),
            current_period_end=now + timedelta(days=days - days_ago),
        )  # fmt: skip
    return user, insert(db, "brands", user_id=user, domain="shop.example")


def left(db: Connection, user: UUID) -> int:
    row = db.execute("select private.available_credits(%s)", (user,)).fetchone()
    assert row is not None
    number: int = row[0]
    return number


def top_up(db: Connection, user: UUID, amount: int = 10) -> UUID:
    now = datetime.now(UTC)
    row = db.execute(
        "select id from private.grant_credits(%s, 'top_up', %s, %s, %s, %s)",
        (user, amount, now - timedelta(minutes=1), now + timedelta(days=365), str(uuid4())),
    ).fetchone()
    assert row is not None
    grant: UUID = row[0]
    return grant


def run(
    db: Connection,
    user: UUID,
    brand: UUID,
    *,
    key: str | None = None,
    action: str = "rewrite_section",
    generate: Any = None,
    save: Any = None,
    quantity: int = 1,
) -> Any:
    rights = load(db, user)
    return credits.run_metered(
        db,
        rights,
        brand_id=brand,
        action=action,
        quantity=quantity,
        key=key or str(uuid4()),
        generate=generate or (lambda: "draft"),
        save=save or (lambda connection, result: None),
    )


def test_a_paid_plan_receives_its_monthly_credits_once_per_cycle(db: Connection) -> None:
    user, _ = account(db, "pro")
    rights = load(db, user)
    for _ in range(3):
        credits.ensure_monthly_credits(db, rights)
    assert left(db, user) == 60
    grant = db.execute(
        "select kind, valid_from, expires_at from credit_grants where user_id = %s", (user,)
    ).fetchall()
    assert grant == [("monthly", rights.cycle.start, rights.cycle.end)]


def test_free_receives_no_credits(db: Connection) -> None:
    user, _ = account(db, None)
    credits.ensure_monthly_credits(db, load(db, user))
    assert left(db, user) == 0


def test_last_cycles_credits_do_not_roll_over(db: Connection) -> None:
    user, _ = account(db, "starter", days_ago=40, days=365)
    old = load(db, user, now=datetime.now(UTC) - timedelta(days=20))
    credits.ensure_monthly_credits(db, old)
    credits.ensure_monthly_credits(db, load(db, user))
    assert left(db, user) == 20


def test_free_is_asked_to_upgrade_before_anything_is_reserved(db: Connection) -> None:
    user, brand = account(db, None)
    called: list[bool] = []
    with pytest.raises(HTTPException) as refused:
        run(db, user, brand, generate=lambda: called.append(True))
    assert refused.value.status_code == 402
    assert refused.value.detail["required_plan"] == "starter"
    assert called == []
    assert db.execute(
        "select count(*) from credit_reservations where user_id = %s", (user,)
    ).fetchone() == (0,)


@pytest.mark.parametrize(
    ("plan", "required"), [("starter", "pro"), ("pro", "agency"), ("agency", None)]
)
def test_without_credits_the_action_offers_a_top_up_or_a_plan(
    db: Connection, plan: str, required: str | None
) -> None:
    user, brand = account(db, plan)
    rights = load(db, user)
    monthly = rights.limit("credits_month") or 0
    for _ in range(monthly // 2):
        run(db, user, brand)
    with pytest.raises(HTTPException) as refused:
        run(db, user, brand)
    assert refused.value.status_code == 402
    assert refused.value.detail["code"] == "no_credits"
    assert refused.value.detail["required_plan"] == required
    assert "10 credits" in refused.value.detail["message"]


def test_delivery_charges_the_price_of_the_action(db: Connection) -> None:
    user, brand = account(db)
    outcome = run(db, user, brand, action="article")
    assert outcome.result == "draft"
    assert outcome.reservation.state == "charged"
    assert outcome.reservation.charged_credits == 3
    assert left(db, user) == 17


def test_a_failed_generation_charges_nothing(db: Connection) -> None:
    user, brand = account(db)

    def fail() -> str:
        raise ProviderDownError

    with pytest.raises(ProviderDownError):
        run(db, user, brand, key="k", generate=fail)
    assert left(db, user) == 20
    state = db.execute(
        "select state, reason from credit_reservations where user_id = %s", (user,)
    ).fetchone()
    assert state == ("released", "generation_failed")


def test_a_result_that_cannot_be_saved_is_not_charged(db: Connection) -> None:
    user, brand = account(db)

    def save(connection: Connection, result: str) -> None:
        connection.execute("select 1/0")

    with pytest.raises(psycopg.errors.DivisionByZero):
        run(db, user, brand, save=save)
    assert left(db, user) == 20


def test_the_charge_is_saved_with_the_result_or_not_at_all(db: Connection) -> None:
    """The result row and the charge commit together: a failure after saving undoes both."""
    user, brand = account(db)
    db.execute("create temporary table results (text text)")

    def save(connection: Connection, result: str) -> None:
        connection.execute("insert into results values (%s)", (result,))
        raise RuntimeError("crash after the insert")

    with pytest.raises(RuntimeError):
        run(db, user, brand, save=save)
    assert db.execute("select count(*) from results").fetchone() == (0,)
    assert left(db, user) == 20


def test_a_batch_pays_for_what_was_delivered(db: Connection) -> None:
    user, brand = account(db, "pro")
    outcome = run(db, user, brand, action="page_builder_page", quantity=5, save=lambda c, r: 3)
    assert outcome.reservation.charged_credits == 6
    assert left(db, user) == 54


def test_monthly_credits_are_spent_before_a_top_up(db: Connection) -> None:
    user, brand = account(db)
    grant = top_up(db, user)
    for _ in range(10):
        run(db, user, brand)
    assert db.execute("select remaining from credit_grants where id = %s", (grant,)).fetchone() == (
        10,
    )
    run(db, user, brand)
    assert db.execute("select remaining from credit_grants where id = %s", (grant,)).fetchone() == (
        8,
    )


def test_a_retry_after_delivery_does_not_generate_or_charge_again(db: Connection) -> None:
    user, brand = account(db)
    run(db, user, brand, key="once")
    calls: list[bool] = []
    with pytest.raises(ReservationSettledError) as settled:
        run(db, user, brand, key="once", generate=lambda: calls.append(True))
    assert settled.value.reservation.state == "charged"
    assert calls == []
    assert left(db, user) == 18


def test_a_key_cannot_be_reused_for_another_action(db: Connection) -> None:
    user, brand = account(db)
    run(db, user, brand, key="k")
    with pytest.raises(HTTPException) as refused:
        run(db, user, brand, key="k", action="article")
    assert (refused.value.status_code, refused.value.detail["code"]) == (409, "key_reused")


def test_rejecting_every_edit_refunds(db: Connection) -> None:
    user, brand = account(db)
    outcome = run(db, user, brand)
    assert left(db, user) == 18
    for _ in range(2):  # A retry changes nothing.
        refunded = credits.refund(db, outcome.reservation.id, "all_edits_rejected")
    assert refunded.state == "refunded"
    assert left(db, user) == 20


def test_100_concurrent_retries_generate_once_and_charge_once(
    database_url: str, db: Connection
) -> None:
    """FR-10.7: one click sent 100 times. Fifty connections at once (the test database allows about
    100 in all), each retrying twice. One request generates; none pays twice."""
    user, brand = account(db)
    credits.ensure_monthly_credits(db, load(db, user))
    generated: list[int] = []
    outcomes: list[str] = []
    errors: list[BaseException] = []
    start = threading.Barrier(50)
    lock = threading.Lock()

    def generate() -> str:
        with lock:
            generated.append(1)
        threading.Event().wait(0.5)  # A slow provider, so the others arrive while it works.
        return "draft"

    def click() -> None:
        try:
            with psycopg.connect(database_url, autocommit=True) as connection:
                start.wait(timeout=30)
                for _ in range(2):
                    try:
                        run(connection, user, brand, key="one click", generate=generate)
                        outcomes.append("delivered")
                    except GenerationInProgressError:
                        outcomes.append("in progress")
                    except ReservationSettledError as settled:
                        outcomes.append(settled.reservation.state)
        except BaseException as error:  # reported below
            errors.append(error)

    threads = [threading.Thread(target=click) for _ in range(50)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert errors == []
    assert len(outcomes) == 100
    assert len(generated) == 1
    assert outcomes.count("delivered") == 1
    assert set(outcomes) <= {"delivered", "in progress", "charged"}
    assert left(db, user) == 18
    rows = db.execute(
        "select state, charged_credits from credit_reservations where user_id = %s", (user,)
    ).fetchall()
    assert rows == [("charged", 2)]


def test_concurrent_actions_never_spend_more_than_the_balance(
    database_url: str, db: Connection
) -> None:
    """Twenty different rewrites at once with 20 credits: exactly ten are delivered."""
    user, brand = account(db)
    credits.ensure_monthly_credits(db, load(db, user))
    outcomes: list[str] = []
    start = threading.Barrier(20)

    def click() -> None:
        with psycopg.connect(database_url, autocommit=True) as connection:
            start.wait(timeout=30)
            try:
                run(connection, user, brand)
                outcomes.append("delivered")
            except HTTPException as refused:
                outcomes.append(refused.detail["code"])

    threads = [threading.Thread(target=click) for _ in range(20)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(outcomes) == ["delivered"] * 10 + ["no_credits"] * 10
    assert left(db, user) == 0


def test_a_reservation_left_by_a_crashed_worker_is_released(db: Connection) -> None:
    user, brand = account(db)
    rights = load(db, user)
    credits.ensure_monthly_credits(db, rights)
    reservation = credits.reserve(
        db, rights, brand_id=brand, action="article", quantity=1, key="crashed",
        hold=timedelta(seconds=0.001),
    )  # fmt: skip
    assert left(db, user) == 17
    threading.Event().wait(0.01)
    assert credits.release_expired(db) >= 1
    assert left(db, user) == 20
    assert reservation.id


def test_the_service_needs_an_autocommit_connection(database_url: str, db: Connection) -> None:
    """A reservation must count for every other request at once, so it commits by itself."""
    user, _ = account(db)
    with psycopg.connect(database_url) as connection:
        rights = load(connection, user)
        with pytest.raises(RuntimeError, match="autocommit"):
            credits.ensure_monthly_credits(connection, rights)


def test_no_new_monthly_credits_during_grace(db: Connection) -> None:
    user, _ = account(db, "starter", days_ago=33)  # The period ended two days ago, unrenewed.
    rights = load(db, user)
    assert rights.source == "grace"
    credits.ensure_monthly_credits(db, rights)
    assert left(db, user) == 0


def subscribe_now(db: Connection, user: UUID, plan: str, status: str = "active") -> None:
    """Ends the current subscription and starts a new one today, as a webhook would."""
    now = datetime.now(UTC)
    db.execute("update subscriptions set status = 'ended' where user_id = %s", (user,))
    insert(
        db, "subscriptions", user_id=user, plan_id=plan, status=status, provider="stripe",
        currency="USD", period="month", current_period_start=now - timedelta(seconds=1),
        current_period_end=now + timedelta(days=31),
    )  # fmt: skip


def test_trial_credits_end_when_the_paid_plan_starts(db: Connection) -> None:
    """BR-12: two months' credits are never live at once."""
    user = create_user(db)
    now = datetime.now(UTC)
    insert(
        db, "subscriptions", user_id=user, plan_id="starter", status="trialing",
        current_period_start=now - timedelta(days=13), current_period_end=now + timedelta(days=1),
        trial_end=now + timedelta(days=1),
    )  # fmt: skip
    brand = insert(db, "brands", user_id=user, domain="shop.example")
    rights = load(db, user)
    credits.ensure_monthly_credits(db, rights)
    expires = db.execute(
        "select expires_at from credit_grants where user_id = %s", (user,)
    ).fetchone()
    assert expires == (rights.trial_ends_at,)  # Not a month from the start of the trial.
    run(db, user, brand)
    assert left(db, user) == 18
    subscribe_now(db, user, "starter")
    credits.ensure_monthly_credits(db, load(db, user))
    assert left(db, user) == 20


def test_an_upgrade_replaces_the_allowance_once(db: Connection) -> None:
    user, brand = account(db, "starter")
    run(db, user, brand)
    subscribe_now(db, user, "pro")
    for _ in range(3):
        credits.ensure_monthly_credits(db, load(db, user))
    assert left(db, user) == 60


def test_a_reservation_in_a_replaced_grant_can_still_be_charged(db: Connection) -> None:
    user, brand = account(db, "starter")
    rights = load(db, user)
    held = credits.reserve(db, rights, brand_id=brand, action="article", quantity=1, key="held")
    subscribe_now(db, user, "pro")
    credits.ensure_monthly_credits(db, load(db, user))
    assert credits.charge(db, held.id).state == "charged"
    assert left(db, user) == 60


@pytest.mark.parametrize(("plan", "add_on"), [("starter", "credits_10"), ("agency", "credits_10")])
def test_the_top_up_offer_is_machine_readable(db: Connection, plan: str, add_on: str) -> None:
    user, brand = account(db, plan)
    db.execute("select private.revoke_grant(id) from credit_grants where user_id = %s", (user,))
    credits.ensure_monthly_credits(db, load(db, user))
    db.execute("select private.revoke_grant(id) from credit_grants where user_id = %s", (user,))
    with pytest.raises(HTTPException) as refused:
        run(db, user, brand)
    assert refused.value.detail["required_add_on"] == add_on


def test_a_trial_is_not_offered_a_top_up(db: Connection) -> None:
    user = create_user(db)
    now = datetime.now(UTC)
    insert(
        db, "subscriptions", user_id=user, plan_id="starter", status="trialing",
        current_period_start=now - timedelta(days=2), current_period_end=now + timedelta(days=12),
        trial_end=now + timedelta(days=12),
    )  # fmt: skip
    brand = insert(db, "brands", user_id=user, domain="shop.example")
    for _ in range(10):
        run(db, user, brand)
    with pytest.raises(HTTPException) as refused:
        run(db, user, brand)
    assert refused.value.detail["required_add_on"] is None
    assert refused.value.detail["required_plan"] == "pro"


def test_an_action_that_costs_nothing_is_still_recorded(db: Connection) -> None:
    user, brand = account(db, "starter")
    outcome = run(db, user, brand, action="json_ld")
    assert (outcome.reservation.state, outcome.reservation.charged_credits) == ("charged", 0)
    assert left(db, user) == 20


def test_another_accounts_brand_is_404(db: Connection) -> None:
    user, _ = account(db, "starter")
    _, other_brand = account(db, "starter")
    with pytest.raises(HTTPException) as refused:
        run(db, user, other_brand)
    assert refused.value.status_code == 404


def test_a_generation_that_outlives_its_hold_is_not_charged(db: Connection) -> None:
    user, brand = account(db, "starter")

    def slow() -> str:
        db.execute("update credit_reservations set expires_at = now() where user_id = %s", (user,))
        credits.release_expired(db)
        return "late"

    with pytest.raises(HTTPException) as refused:
        run(db, user, brand, generate=slow)
    assert (refused.value.status_code, refused.value.detail["code"]) == (409, "generation_expired")
    assert left(db, user) == 20


@pytest.mark.parametrize("stale_first", [True, False])
def test_stale_rights_never_end_a_later_months_credits(db: Connection, stale_first: bool) -> None:
    """Two requests around a cycle boundary, in either order: this month's credits stay."""
    user, _ = account(db, "starter", days_ago=31, days=365)
    now = datetime.now(UTC)
    fresh = load(db, user)
    stale = load(db, user, now=fresh.cycle.start - timedelta(seconds=1))
    assert stale.cycle.end == fresh.cycle.start
    order = [stale, fresh] if stale_first else [fresh, stale]
    for rights in order:
        credits.ensure_monthly_credits(db, rights)
    assert left(db, user) == 20
    assert now < fresh.cycle.end


@pytest.mark.parametrize("stale_first", [True, False])
def test_stale_rights_from_before_an_upgrade_never_end_the_new_allowance(
    db: Connection, stale_first: bool
) -> None:
    """A request that read Starter rights just before the upgrade committed, in either order."""
    user, _ = account(db, "starter")
    stale = load(db, user)
    db.execute("update subscriptions set plan_id = 'pro' where user_id = %s", (user,))
    fresh = load(db, user)
    assert stale.cycle.start == fresh.cycle.start
    order = [stale, fresh] if stale_first else [fresh, stale]
    for rights in order:
        credits.ensure_monthly_credits(db, rights)
    credits.ensure_monthly_credits(db, fresh)
    assert left(db, user) == 60


def test_a_smaller_allowance_in_the_same_cycle_adds_nothing(db: Connection) -> None:
    user, _ = account(db, "pro")
    credits.ensure_monthly_credits(db, load(db, user))
    db.execute("update subscriptions set plan_id = 'starter' where user_id = %s", (user,))
    credits.ensure_monthly_credits(db, load(db, user))
    assert left(db, user) == 60


def test_usage_after_an_upgrade_counts_only_the_live_allowance(
    db: Connection, database_url: str
) -> None:
    user, brand = account(db, "starter")
    run(db, user, brand)
    subscribe_now(db, user, "pro")
    credits.ensure_monthly_credits(db, load(db, user))
    row = db.execute(
        "select coalesce(sum(credits), 0) from credit_grants where user_id = %s "
        "and kind = 'monthly' and revoked_at is null",
        (user,),
    ).fetchone()
    assert row == (60,)
