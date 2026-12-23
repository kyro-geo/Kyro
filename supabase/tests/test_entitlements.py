"""The entitlement service (BR-46, Algorithm 14, FR-10.2, FR-10.14) against a real database.

Every decision is read from the plans table, the account's subscription, its add-ons and its
overrides. Nothing that the browser sends takes part in it.
"""

import threading
from collections.abc import Iterator
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest
from fastapi import HTTPException
from kyro_api import entitlements
from kyro_api.entitlements import Entitlements, load
from psycopg.types.json import Jsonb
from seed import create_user, insert

Connection = psycopg.Connection[Any]
NOW = datetime(2027, 1, 15, 12, tzinfo=UTC)
ORDER = ["free", "starter", "pro", "agency"]

# SRS Table 3.3 and CLAUDE.md Section 11: the plan that a gate needs first.
FEATURE_GATES = {
    "weekly_probing": "starter",
    "question_review": "starter",
    "google_data": "starter",
    "share_of_voice": "starter",
    "topic_gaps": "starter",
    "improve_fixes": "starter",
    "blog_writer": "starter",
    "export": "starter",
    "weekly_email": "starter",
    "pdf_report": "starter",
    "new_competitor_pages": "pro",
    "page_builder": "pro",
    "white_label": "agency",
}
# Features that Free has in part: the part is enough for "any", Starter is needed for all of it.
PARTIAL = {"ai_queries": "snapshot", "accuracy_check": "snapshot", "improve_diagnosis": "view"}


@pytest.fixture
def db(database_url: str) -> Iterator[Connection]:
    with psycopg.connect(database_url, autocommit=True) as connection:
        yield connection
        connection.execute("delete from auth.users where email like '%@example.test'")


def subscribe(
    db: Connection,
    user: UUID,
    plan: str,
    status: str = "active",
    *,
    start: datetime = NOW - timedelta(days=10),
    period: str = "month",
    **values: Any,
) -> UUID:
    end = start + (timedelta(days=365) if period == "year" else timedelta(days=31))
    if status == "trialing":
        values.setdefault("trial_end", start + timedelta(days=14))
        return insert(
            db, "subscriptions", user_id=user, plan_id=plan, status=status,
            current_period_start=start, current_period_end=end, **values,
        )  # fmt: skip
    if status == "past_due":
        values.setdefault("past_due_since", NOW - timedelta(days=2))
    return insert(
        db, "subscriptions", user_id=user, plan_id=plan, status=status, provider="stripe",
        currency="USD", period=period, current_period_start=start, current_period_end=end,
        **values,
    )  # fmt: skip


def plan_of(db: Connection, user: UUID, now: datetime = NOW) -> Entitlements:
    return load(db, user, now=now)


def test_an_account_without_a_subscription_is_on_free(db: Connection) -> None:
    rights = plan_of(db, create_user(db))
    assert (rights.plan.id, rights.source) == ("free", "free")
    assert rights.limit("questions") == 10
    assert rights.engines == ("gemini",)


@pytest.mark.parametrize("plan", ORDER[1:])
def test_an_active_subscription_gives_its_plan(db: Connection, plan: str) -> None:
    user = create_user(db)
    subscribe(db, user, plan)
    rights = plan_of(db, user)
    assert (rights.plan.id, rights.source) == (plan, "subscription")


def test_a_trial_counts_as_starter_until_it_ends(db: Connection) -> None:
    user = create_user(db)
    subscribe(db, user, "starter", "trialing", start=NOW - timedelta(days=13))
    assert (plan_of(db, user).plan.id, plan_of(db, user).source) == ("starter", "trial")
    # Day 15: Free, even if the job that ends the trial has not run yet (BR-48).
    later = NOW + timedelta(days=1, seconds=1)
    assert plan_of(db, user, later).plan.id == "free"


def test_a_failed_payment_keeps_the_plan_for_seven_days(db: Connection) -> None:
    user = create_user(db)
    subscribe(db, user, "pro", "past_due", past_due_since=NOW - timedelta(days=6, hours=23))
    assert (plan_of(db, user).plan.id, plan_of(db, user).source) == ("pro", "grace")
    assert plan_of(db, user, NOW + timedelta(hours=2)).plan.id == "free"


def test_a_cancelled_plan_lasts_to_the_end_of_the_paid_period(db: Connection) -> None:
    user = create_user(db)
    subscribe(db, user, "pro", start=NOW - timedelta(days=30), cancel_at_period_end=True)
    assert plan_of(db, user).plan.id == "pro"
    assert plan_of(db, user, NOW + timedelta(days=2)).plan.id == "free"


def test_an_ended_subscription_is_free(db: Connection) -> None:
    user = create_user(db)
    subscribe(db, user, "agency", "ended")
    assert plan_of(db, user).plan.id == "free"


@pytest.mark.parametrize("feature", sorted(FEATURE_GATES))
def test_each_gate_names_the_cheapest_plan_that_has_it(db: Connection, feature: str) -> None:
    needed = FEATURE_GATES[feature]
    for plan in ORDER:
        user = create_user(db)
        if plan != "free":
            subscribe(db, user, plan)
        rights = plan_of(db, user)
        if ORDER.index(plan) >= ORDER.index(needed):
            assert rights.allows(feature), (feature, plan)
            rights.require(feature)
        else:
            assert not rights.allows(feature), (feature, plan)
            with pytest.raises(HTTPException) as refused:
                rights.require(feature)
            assert refused.value.status_code == 402
            assert refused.value.detail["required_plan"] == needed
            assert refused.value.detail["code"] == "plan_required"


@pytest.mark.parametrize(("feature", "part"), sorted(PARTIAL.items()))
def test_a_partial_feature(db: Connection, feature: str, part: str) -> None:
    rights = plan_of(db, create_user(db))
    assert rights.features[feature] == part
    assert rights.allows(feature, entitlements.PART)
    assert not rights.allows(feature)
    with pytest.raises(HTTPException) as refused:
        rights.require(feature)
    assert refused.value.detail["required_plan"] == "starter"


def test_an_unknown_feature_is_a_mistake_not_a_refusal(db: Connection) -> None:
    rights = plan_of(db, create_user(db))
    with pytest.raises(KeyError):
        rights.allows("no_such_feature")
    with pytest.raises(KeyError):
        rights.limit("no_such_limit")


@pytest.mark.parametrize(
    ("metric", "plan", "used", "required"),
    [
        ("questions", "free", 10, "starter"),
        ("questions", "starter", 15, "pro"),
        ("questions", "pro", 40, "agency"),
        ("questions", "starter", 40, "agency"),  # 41 do not fit on Pro either.
        ("brands", "free", 1, "agency"),
        ("brands", "pro", 1, "agency"),
        ("competitors_per_brand", "free", 0, "starter"),
        ("competitors_per_brand", "starter", 2, "pro"),
        ("spot_checks_month", "starter", 4, "pro"),
        ("pages_per_scan", "free", 10, "starter"),
        ("offsite_drafts_month", "pro", 150, "agency"),
        ("keyword_rows", "starter", 10, "pro"),
    ],
)
def test_a_limit_names_the_next_plan_that_fits(
    db: Connection, metric: str, plan: str, used: int, required: str
) -> None:
    user = create_user(db)
    if plan != "free":
        subscribe(db, user, plan)
    rights = plan_of(db, user)
    limit = rights.limit(metric)
    assert limit is not None
    rights.require_room(metric, limit - 1)
    with pytest.raises(HTTPException) as refused:
        rights.require_room(metric, used)
    assert refused.value.status_code == 402
    assert refused.value.detail["required_plan"] == required
    assert refused.value.detail["code"] == "limit_reached"


@pytest.mark.parametrize(
    ("metric", "plan", "used"),
    [
        ("brands", "agency", 5),
        ("scans_per_brand_day", "pro", 5),  # Fair use: the same on every plan (BR-44).
        ("refreshes_per_section_day", "free", 2),
    ],
)
def test_no_plan_has_more_so_the_answer_is_429(
    db: Connection, metric: str, plan: str, used: int
) -> None:
    user = create_user(db)
    if plan != "free":
        subscribe(db, user, plan)
    with pytest.raises(HTTPException) as refused:
        plan_of(db, user).require_room(metric, used)
    assert refused.value.status_code == 429
    assert refused.value.detail["required_plan"] is None


def test_no_limit_means_no_limit(db: Connection) -> None:
    user = create_user(db)
    subscribe(db, user, "pro")
    rights = plan_of(db, user)
    assert rights.limit("keyword_rows") is None
    rights.require_room("keyword_rows", 10**9)


def test_extra_questions_add_to_a_paid_plan(db: Connection) -> None:
    user = create_user(db)
    subscribe(db, user, "starter")
    insert(
        db, "subscription_add_ons", user_id=user, add_on_id="questions_25", quantity=2,
        status="active", current_period_end=NOW + timedelta(days=10),
    )  # fmt: skip
    rights = plan_of(db, user)
    assert rights.limit("questions") == 15 + 50
    rights.require_room("questions", 64)
    # Counted through the 7-day grace after its period (BR-52), then no more.
    assert plan_of(db, user, NOW + timedelta(days=16)).limit("questions") == 15 + 50
    assert plan_of(db, user, NOW + timedelta(days=18)).limit("questions") == 15


def test_extra_questions_do_nothing_on_free(db: Connection) -> None:
    user = create_user(db)
    insert(
        db, "subscription_add_ons", user_id=user, add_on_id="questions_25",
        status="active", current_period_end=NOW + timedelta(days=20),
    )  # fmt: skip
    assert plan_of(db, user).limit("questions") == 10


def test_an_override_changes_one_account_until_it_expires(db: Connection) -> None:
    user, other = create_user(db), create_user(db)
    for key, value in (("questions", 12), ("page_builder", True)):
        insert(
            db, "entitlement_overrides", user_id=user, key=key, value=Jsonb(value),
            reason="support case", expires_at=NOW + timedelta(days=1),
        )  # fmt: skip
    rights = plan_of(db, user)
    assert rights.limit("questions") == 12
    assert rights.allows("page_builder")
    assert plan_of(db, other).limit("questions") == 10
    later = plan_of(db, user, NOW + timedelta(days=2))
    assert later.limit("questions") == 10
    assert not later.allows("page_builder")


@pytest.mark.parametrize(
    ("key", "value"), [("questions", "many"), ("questions", -1), ("page_builder", 3), ("nope", 1)]
)
def test_an_override_that_makes_no_sense_is_ignored(db: Connection, key: str, value: Any) -> None:
    user = create_user(db)
    insert(
        db, "entitlement_overrides", user_id=user, key=key, value=Jsonb(value),
        reason="typo", expires_at=NOW + timedelta(days=1),
    )  # fmt: skip
    rights = plan_of(db, user)
    assert rights.limit("questions") == 10
    assert not rights.allows("page_builder")


@pytest.mark.parametrize(
    ("anchor", "now", "start"),
    [
        (datetime(2026, 12, 3, 9, tzinfo=UTC), datetime(2027, 1, 2, tzinfo=UTC), date(2026, 12, 3)),
        (
            datetime(2026, 12, 3, 9, tzinfo=UTC),
            datetime(2027, 1, 3, 10, tzinfo=UTC),
            date(2027, 1, 3),
        ),
        # A month without the 31st ends on its last day.
        (
            datetime(2027, 1, 31, tzinfo=UTC),
            datetime(2027, 2, 28, 1, tzinfo=UTC),
            date(2027, 2, 28),
        ),
        (datetime(2027, 1, 31, tzinfo=UTC), datetime(2027, 3, 30, tzinfo=UTC), date(2027, 2, 28)),
        (
            datetime(2027, 1, 31, tzinfo=UTC),
            datetime(2027, 3, 31, 1, tzinfo=UTC),
            date(2027, 3, 31),
        ),
    ],
)
def test_the_monthly_cycle_follows_the_billing_date(
    anchor: datetime, now: datetime, start: date
) -> None:
    cycle = entitlements.month_cycle(anchor, now)
    assert cycle.start.date() == start
    assert cycle.start <= now < cycle.end


def test_a_yearly_plan_has_a_new_cycle_each_month(db: Connection) -> None:
    user = create_user(db)
    start = datetime(2026, 10, 5, 8, tzinfo=UTC)
    subscribe(db, user, "pro", start=start, period="year")
    cycle = plan_of(db, user).cycle
    assert (cycle.start, cycle.end) == (
        datetime(2027, 1, 5, 8, tzinfo=UTC),
        datetime(2027, 2, 5, 8, tzinfo=UTC),
    )


def test_free_counts_months_from_sign_up(db: Connection) -> None:
    user = create_user(db)
    db.execute(
        "update profiles set created_at = %s where id = %s", (NOW - timedelta(days=40), user)
    )
    cycle = plan_of(db, user).cycle
    assert cycle.start == NOW - timedelta(days=40) + timedelta(days=31)


def counted(
    db: Connection, user: UUID, metric: str, amount: int = 1, key: str | None = None
) -> None:
    with db.transaction():
        plan_of(db, user).use(db, metric, amount=amount, key=key or str(uuid4()))


def test_a_counted_limit_refuses_the_action_after_the_last(db: Connection) -> None:
    user = create_user(db)
    subscribe(db, user, "starter")
    for _ in range(4):
        counted(db, user, "spot_checks_month")
    with pytest.raises(HTTPException) as refused:
        counted(db, user, "spot_checks_month")
    assert (refused.value.status_code, refused.value.detail["required_plan"]) == (402, "pro")


def test_a_counted_refusal_carries_the_callers_code(db: Connection) -> None:
    user = create_user(db)
    subscribe(db, user, "starter")
    for _ in range(4):
        counted(db, user, "spot_checks_month")
    with db.transaction(), pytest.raises(HTTPException) as refused:
        plan_of(db, user).use(db, "spot_checks_month", key=str(uuid4()), code="spot_check_limit")
    assert refused.value.detail["code"] == "spot_check_limit"


def test_a_retry_counts_once(db: Connection) -> None:
    user = create_user(db)
    subscribe(db, user, "starter")
    for _ in range(10):
        counted(db, user, "spot_checks_month", key="same click")
    counted(db, user, "spot_checks_month", amount=3)


def test_a_counted_limit_resets_with_the_cycle(db: Connection) -> None:
    user = create_user(db)
    subscribe(db, user, "starter", start=NOW - timedelta(days=40), period="year")
    old = plan_of(db, user, NOW - timedelta(days=20))
    with db.transaction():
        old.use(db, "spot_checks_month", amount=4, key="last month")
    counted(db, user, "spot_checks_month", amount=4)


def test_counting_needs_a_transaction(db: Connection) -> None:
    user = create_user(db)
    with pytest.raises(RuntimeError):
        plan_of(db, user).use(db, "spot_checks_month", key="k")


def test_a_metric_without_a_period_cannot_be_counted(db: Connection) -> None:
    with db.transaction(), pytest.raises(ValueError, match="period"):
        plan_of(db, create_user(db)).use(db, "questions", key="k")


def test_concurrent_use_stays_inside_the_limit(database_url: str, db: Connection) -> None:
    """Twenty clicks at once on Pro, which allows 8 spot-checks: exactly 8 pass."""
    user = create_user(db)
    subscribe(db, user, "pro")
    passed: list[bool] = []
    errors: list[BaseException] = []
    start = threading.Barrier(20)

    def click() -> None:
        try:
            with psycopg.connect(database_url, autocommit=True) as connection:
                start.wait()
                try:
                    counted(connection, user, "spot_checks_month")
                    passed.append(True)
                except HTTPException as refused:
                    assert refused.status_code == 402
                    passed.append(False)
        except BaseException as error:  # reported below
            errors.append(error)

    threads = [threading.Thread(target=click) for _ in range(20)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert errors == []
    assert passed.count(True) == 8
    row = db.execute(
        "select sum(amount) from usage_events where user_id = %s and metric = 'spot_checks_month'",
        (user,),
    ).fetchone()
    assert row == (8,)


def test_a_customer_cannot_read_another_accounts_plan(database_url: str, db: Connection) -> None:
    """The service reads as the server. It refuses to run with a customer's rights, where Row Level
    Security would hide the overrides and could make a plan look smaller or larger."""
    user = create_user(db)
    with psycopg.connect(database_url) as connection:
        connection.execute("set role kyro_user")
        with pytest.raises(RuntimeError, match="server"):
            load(connection, user)


def test_the_cycle_is_the_same_in_any_time_zone() -> None:
    """The database may return times in another zone. The cycle is counted in UTC."""
    from zoneinfo import ZoneInfo

    anchor = datetime(2026, 1, 1, 1, tzinfo=ZoneInfo("Asia/Karachi"))  # 31 Dec, 20:00 UTC
    now = datetime(2026, 2, 28, 22, tzinfo=UTC)
    cycle = entitlements.month_cycle(anchor, now)
    assert cycle.start <= now < cycle.end
    assert cycle.start == datetime(2026, 2, 28, 20, tzinfo=UTC)


def test_an_active_plan_that_was_never_renewed_ends_after_the_grace(db: Connection) -> None:
    """A lost webhook, or a wallet payment that does not renew, must not keep a plan forever."""
    user = create_user(db)
    subscribe(db, user, "pro", start=NOW - timedelta(days=31 + 6))
    assert (plan_of(db, user).plan.id, plan_of(db, user).source) == ("pro", "grace")
    assert plan_of(db, user, NOW + timedelta(days=1, hours=1)).plan.id == "free"


def test_a_feature_taken_away_names_a_higher_plan(db: Connection) -> None:
    user = create_user(db)
    subscribe(db, user, "pro")
    insert(
        db, "entitlement_overrides", user_id=user, key="blog_writer", value=Jsonb(False),
        reason="abuse", expires_at=NOW + timedelta(days=1),
    )  # fmt: skip
    with pytest.raises(HTTPException) as refused:
        plan_of(db, user).require("blog_writer")
    assert refused.value.detail["required_plan"] == "agency"


def test_a_feature_no_higher_plan_has_is_403(db: Connection) -> None:
    user = create_user(db)
    subscribe(db, user, "agency")
    insert(
        db, "entitlement_overrides", user_id=user, key="white_label", value=Jsonb(False),
        reason="abuse", expires_at=NOW + timedelta(days=1),
    )  # fmt: skip
    with pytest.raises(HTTPException) as refused:
        plan_of(db, user).require("white_label")
    assert refused.value.status_code == 403


@pytest.mark.parametrize("key", ["pages_per_scan", "brands", "scans_per_brand_day", "questions"])
def test_no_limit_is_only_allowed_where_a_plan_has_none(db: Connection, key: str) -> None:
    """These limits have a number on every plan, so the code that uses them needs one."""
    user = create_user(db)
    insert(
        db, "entitlement_overrides", user_id=user, key=key, value=Jsonb(None),
        reason="typo", expires_at=NOW + timedelta(days=1),
    )  # fmt: skip
    assert plan_of(db, user).limit(key) is not None


def test_a_limit_above_every_plan_does_not_claim_all_plans_agree(db: Connection) -> None:
    user = create_user(db)
    subscribe(db, user, "agency")
    with pytest.raises(HTTPException) as refused:
        plan_of(db, user).require_room("brands", 5)
    assert "every plan" not in refused.value.detail["message"]


def test_the_top_plan_can_still_buy_extra_questions(db: Connection) -> None:
    user = create_user(db)
    subscribe(db, user, "agency")
    with pytest.raises(HTTPException) as refused:
        plan_of(db, user).require_room("questions", 75)
    assert (refused.value.status_code, refused.value.detail["required_plan"]) == (402, None)
    assert refused.value.detail["required_add_on"] == "questions_25"
