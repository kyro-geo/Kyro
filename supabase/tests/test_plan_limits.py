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
    assert plans.reconcile(db, user, now=NOW + timedelta(days=11)).paused == 25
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
