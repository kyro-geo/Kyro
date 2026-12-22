"""The trial and what a plan change does to brands and questions (FR-10.6, FR-10.13, FR-10.15,
FT-110, FT-115, BR-47, BR-48, BR-52, Algorithm 15, D-076). Nothing is deleted: extra brands are
archived, extra questions paused, and both come back on re-upgrade."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest
from kyro_api import entitlements
from kyro_api.billing import plans
from kyro_api.db import ACT_AS_USER
from seed import create_user, insert

Connection = psycopg.Connection[Any]
NOW = datetime(2026, 12, 22, 9, 0, tzinfo=UTC)


def trial(db: Connection, user: UUID, domain: str, now: datetime = NOW) -> bool:
    with db.transaction():
        db.execute("select private.lock_account(%s)", (user,))
        return plans.start_trial(db, user, domain, now=now)


def domain() -> str:
    return f"site-{uuid4().hex[:10]}.example"


def subscribe(db: Connection, user: UUID, plan: str, **values: Any) -> UUID:
    row = {
        "user_id": user, "plan_id": plan, "provider": "stripe", "currency": "USD",
        "period": "month", "status": "active", "current_period_start": NOW - timedelta(days=3),
        "current_period_end": NOW + timedelta(days=27),
    } | values  # fmt: skip
    with db.transaction():
        db.execute("update subscriptions set status = 'ended' where user_id = %s", (user,))
        return insert(db, "subscriptions", **row)


def brand(db: Connection, user: UUID, age_days: int = 0, **values: Any) -> UUID:
    row = {"user_id": user, "domain": domain(), "name": "Shop", "status": "active",
           "created_at": NOW - timedelta(days=age_days)} | values  # fmt: skip
    return insert(db, "brands", **row)


def questions(
    db: Connection, brand_id: UUID, count: int, start: int = 0, **values: Any
) -> list[UUID]:
    ids = []
    for index in range(start, start + count):
        row = {"brand_id": brand_id, "text": f"question {index}", "normalized_text": f"q{index}",
               "is_branded": False, "source": "user", "status": "active",
               "activated_at": NOW - timedelta(days=100 - index)} | values  # fmt: skip
        ids.append(insert(db, "prompts", **row))
    return ids


def statuses(db: Connection, ids: list[UUID]) -> list[tuple[str, str | None]]:
    rows = db.execute(
        "select id, status, pause_reason from prompts where id = any(%s)", (ids,)
    ).fetchall()
    found = {row[0]: (row[1], row[2]) for row in rows}
    return [found[i] for i in ids]


def live_brands(db: Connection, user: UUID) -> set[UUID]:
    rows = db.execute(
        "select id from brands where user_id = %s and archived_at is null", (user,)
    ).fetchall()
    return {row[0] for row in rows}


# The trial ---------------------------------------------------------------------------------


def test_the_first_brand_starts_a_14_day_starter_trial_then_free(db: Connection) -> None:
    user = create_user(db)
    assert trial(db, user, domain())
    rights = entitlements.load(db, user, now=NOW + timedelta(days=13, hours=23))
    assert (rights.plan.id, rights.source) == ("starter", "trial")
    assert rights.trial_ends_at == NOW + timedelta(days=14)
    assert entitlements.load(db, user, now=NOW + timedelta(days=14)).plan.id == "free"


def test_no_second_trial_for_the_account_the_address_or_the_domain(db: Connection) -> None:
    user = create_user(db)
    site = domain()
    assert trial(db, user, site)
    assert not trial(db, user, domain())  # The account had one.
    other = create_user(db)
    assert not trial(db, other, site)  # The domain had one.
    assert entitlements.load(db, other, now=NOW).plan.id == "free"


def test_deleting_the_account_gives_no_new_trial_for_the_same_address(db: Connection) -> None:
    user = create_user(db)
    email = f"again-{uuid4().hex[:8]}@example.test"
    db.execute("update auth.users set email = %s where id = %s", (email, user))
    assert trial(db, user, domain())
    db.execute("delete from auth.users where id = %s", (user,))
    again = create_user(db)
    db.execute("update auth.users set email = %s where id = %s", (email.upper(), again))
    assert not trial(db, again, domain())


def test_an_account_that_already_has_a_brand_gets_no_trial(db: Connection) -> None:
    user = create_user(db)
    brand(db, user)
    assert not trial(db, user, domain())


def test_the_trial_starts_only_inside_the_brands_transaction(db: Connection) -> None:
    with pytest.raises(RuntimeError, match="transaction"):
        plans.start_trial(db, create_user(db), domain(), now=NOW)


def test_the_trial_end_pauses_questions_above_free_and_keeps_every_row(db: Connection) -> None:
    user = create_user(db)
    assert trial(db, user, domain())
    shop = brand(db, user)
    ids = questions(db, shop, 15)
    assert plans.sweep(db, now=NOW + timedelta(days=13)) == 0
    assert plans.sweep(db, now=NOW + timedelta(days=14, minutes=1)) == 1
    # Free has 10: the 5 newest are paused, not deleted (FT-115: data kept).
    assert statuses(db, ids) == [("active", None)] * 10 + [("paused", "plan_limit")] * 5
    ended = db.execute("select status from subscriptions where user_id = %s", (user,)).fetchone()
    assert ended == ("ended",)


# Downgrades and upgrades -------------------------------------------------------------------


def test_agency_to_pro_keeps_the_chosen_brand_and_archives_the_rest(db: Connection) -> None:
    user = create_user(db)
    subscribe(db, user, "agency")
    first, second, third = (brand(db, user, age_days=d) for d in (30, 20, 10))
    subscribe(db, user, "pro")
    result = plans.reconcile(db, user, keep_brand=second, now=NOW)
    assert (result.archived, result.restored) == (2, 0)
    assert live_brands(db, user) == {second}
    reasons = db.execute(
        "select archive_reason, status from brands where id = any(%s)", ([first, third],)
    ).fetchall()
    assert reasons == [("plan_limit", "archived")] * 2
    # Re-upgrade: the archived brands return with their history (FR-10.13).
    subscribe(db, user, "agency")
    assert plans.reconcile(db, user, now=NOW).restored == 2
    assert live_brands(db, user) == {first, second, third}


def test_without_a_choice_the_oldest_active_brand_stays(db: Connection) -> None:
    user = create_user(db)
    setup = brand(db, user, age_days=40, status="setup", name=None)
    oldest = brand(db, user, age_days=30)
    brand(db, user, age_days=10)
    subscribe(db, user, "pro")
    plans.reconcile(db, user, now=NOW)
    assert live_brands(db, user) == {oldest}
    subscribe(db, user, "agency")
    plans.reconcile(db, user, now=NOW)
    status = db.execute("select status from brands where id = %s", (setup,)).fetchone()
    assert status == ("setup",)  # Restored to where it was: never measured.


def test_a_brand_the_owner_archived_is_never_restored(db: Connection) -> None:
    user = create_user(db)
    subscribe(db, user, "agency")
    keep = brand(db, user)
    mine = brand(db, user, status="archived", archived_at=NOW, archive_reason="user")
    plans.reconcile(db, user, now=NOW)
    assert live_brands(db, user) == {keep}
    assert mine not in live_brands(db, user)


def test_questions_above_the_limit_pause_newest_first_and_return_on_upgrade(
    db: Connection,
) -> None:
    user = create_user(db)
    subscribe(db, user, "pro")
    shop = brand(db, user)
    ids = questions(db, shop, 20)
    own_pause = questions(db, shop, 1, start=50, status="paused", pause_reason="user")
    subscribe(db, user, "starter")
    assert plans.reconcile(db, user, now=NOW).paused == 5
    assert statuses(db, ids) == [("active", None)] * 15 + [("paused", "plan_limit")] * 5
    assert plans.reconcile(db, user, now=NOW) == plans.Reconciled()  # Idempotent.
    subscribe(db, user, "pro")
    assert plans.reconcile(db, user, now=NOW).resumed == 5
    assert statuses(db, ids) == [("active", None)] * 20
    assert statuses(db, own_pause) == [("paused", "user")]  # The owner's own pause stays.


def test_agency_questions_are_one_pool_across_brands(db: Connection) -> None:
    user = create_user(db)
    subscribe(db, user, "agency")
    first, second = brand(db, user, age_days=5), brand(db, user, age_days=1)
    older = questions(db, first, 30)
    newer = questions(db, second, 30, start=30)
    subscribe(db, user, "pro")
    plans.reconcile(db, user, keep_brand=first, now=NOW)
    # The second brand is archived with its questions as they were; the first fits in 40.
    assert statuses(db, older) == [("active", None)] * 30
    assert statuses(db, newer) == [("active", None)] * 30
    assert live_brands(db, user) == {first}


def test_extra_questions_add_on_counts_until_it_ends(db: Connection) -> None:
    user = create_user(db)
    subscribe(db, user, "starter")
    shop = brand(db, user)
    ids = questions(db, shop, 40)
    insert(db, "subscription_add_ons", user_id=user, add_on_id="questions_25", status="active",
           current_period_end=NOW + timedelta(days=10))  # fmt: skip
    assert plans.reconcile(db, user, now=NOW).paused == 0
    # Counted through the 7-day grace after its period, then gone.
    assert plans.reconcile(db, user, now=NOW + timedelta(days=16)).paused == 0
    assert plans.reconcile(db, user, now=NOW + timedelta(days=18)).paused == 25
    assert statuses(db, ids).count(("active", None)) == 15


# The hourly sweep --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("values", "ends_at"),
    [
        ({"cancel_at_period_end": True}, timedelta(days=27)),
        ({"status": "past_due", "past_due_since": NOW}, timedelta(days=7)),
        ({}, timedelta(days=27 + 7)),  # Not renewed: the grace of BR-52, then Free.
    ],
)
def test_the_sweep_ends_what_is_over_and_fits_free(
    db: Connection, values: dict[str, Any], ends_at: timedelta
) -> None:
    user = create_user(db)
    subscribe(db, user, "pro", **values)
    shop = brand(db, user)
    ids = questions(db, shop, 12)
    assert plans.sweep(db, now=NOW + ends_at - timedelta(minutes=1)) == 0
    assert statuses(db, ids).count(("active", None)) == 12
    assert plans.sweep(db, now=NOW + ends_at) == 1
    assert statuses(db, ids).count(("paused", "plan_limit")) == 2
    assert plans.sweep(db, now=NOW + ends_at) == 0


# Review follow-ups ---------------------------------------------------------------------------


def test_a_failure_for_one_account_leaves_it_for_the_next_sweep(
    db: Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    first, second = create_user(db), create_user(db)
    for user in (first, second):
        subscribe(db, user, "pro", cancel_at_period_end=True)
        questions(db, brand(db, user), 12)
    real = plans.reconcile
    broken = {first}

    def flaky(connection: Connection, user_id: UUID, **kwargs: Any) -> plans.Reconciled:
        if user_id in broken:
            raise psycopg.errors.DeadlockDetected("simulated")
        return real(connection, user_id, **kwargs)

    monkeypatch.setattr(plans, "reconcile", flaky)
    later = NOW + timedelta(days=28)
    assert plans.sweep(db, now=later) == 1  # The other account is not held up.
    still = db.execute(
        "select status from subscriptions where user_id = %s and status <> 'ended'", (first,)
    ).fetchone()
    assert still == ("active",)  # Not ended without its questions paused.
    broken.clear()
    assert plans.sweep(db, now=later) == 1


def test_a_suggestion_paused_by_a_downgrade_returns_as_a_suggestion(db: Connection) -> None:
    user = create_user(db)
    subscribe(db, user, "starter")
    shop = brand(db, user, status="setup")
    asked = questions(db, shop, 15)
    offered = questions(db, shop, 1, start=20, status="suggested", activated_at=None)
    plans.reconcile(db, user, now=NOW)
    assert statuses(db, offered) == [("paused", "plan_limit")]
    subscribe(db, user, "pro")
    plans.reconcile(db, user, now=NOW)
    assert statuses(db, offered) == [("suggested", None)]
    assert statuses(db, asked) == [("active", None)] * 15


def test_a_restored_brand_returns_to_setup_unless_it_was_measured(db: Connection) -> None:
    user = create_user(db)
    subscribe(db, user, "agency")
    keep = brand(db, user, age_days=30)
    profiled = brand(db, user, age_days=20)  # Named, but never measured.
    subscribe(db, user, "pro")
    plans.reconcile(db, user, keep_brand=keep, now=NOW)
    subscribe(db, user, "agency")
    plans.reconcile(db, user, now=NOW)
    status = db.execute("select status from brands where id = %s", (profiled,)).fetchone()
    assert status == ("setup",)


def test_a_brand_whose_domain_is_live_again_stays_archived(db: Connection) -> None:
    user = create_user(db)
    subscribe(db, user, "agency")
    site = domain()
    keep = brand(db, user, age_days=30)
    old = brand(db, user, age_days=10, domain=site)
    subscribe(db, user, "pro")
    plans.reconcile(db, user, keep_brand=keep, now=NOW)
    again = brand(db, user, domain=site)  # The owner added the same site again.
    subscribe(db, user, "agency")
    plans.reconcile(db, user, now=NOW)
    assert live_brands(db, user) == {keep, again}
    assert old not in live_brands(db, user)


def test_a_customer_cannot_bring_back_a_brand_archived_by_a_downgrade(db: Connection) -> None:
    user = create_user(db)
    archived = brand(db, user, status="archived", archived_at=NOW, archive_reason="plan_limit")
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        with db.transaction():
            db.execute("set local role kyro_user")
            db.execute("update brands set archive_reason = null where id = %s", (archived,))
    with pytest.raises(psycopg.errors.CheckViolation):
        with db.transaction():
            db.execute(ACT_AS_USER, {"user_id": str(user)})
            visible = db.execute("select count(*) from brands where id = %s", (archived,))
            assert visible.fetchone() == (1,)
            db.execute(
                "update brands set status = 'active', archived_at = null where id = %s",
                (archived,),
            )


def test_two_first_brands_at_once_start_one_trial(database_url: str, db: Connection) -> None:
    import threading

    user = create_user(db)
    results: list[bool] = []
    start = threading.Barrier(2)

    def first_brand() -> None:
        with psycopg.connect(database_url, autocommit=True) as connection:
            start.wait()
            results.append(trial(connection, user, domain()))

    threads = [threading.Thread(target=first_brand) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(results) == [False, True]
    count = db.execute("select count(*) from subscriptions where user_id = %s", (user,)).fetchone()
    assert count == (1,)


def test_creating_the_first_brand_through_the_api_starts_the_trial(
    api: Any, db: Connection
) -> None:
    from test_brands_api import login

    headers = login(db)
    site = domain()
    response = api.post("/api/brands", json={"url": site}, headers=headers)
    assert response.status_code == 201
    rights = api.get("/api/account/entitlements", headers=headers).json()
    assert (rights["plan"]["id"], rights["source"]) == ("starter", "trial")
    page_limit = db.execute(
        "select page_limit from crawls where brand_id = %s", (response.json()["id"],)
    ).fetchone()
    assert page_limit == (50,)  # Set up with Starter's limits.
    other = login(db)
    assert api.post("/api/brands", json={"url": site}, headers=other).status_code == 201
    again = api.get("/api/account/entitlements", headers=other).json()
    assert again["plan"]["id"] == "free"  # The domain had its trial.
