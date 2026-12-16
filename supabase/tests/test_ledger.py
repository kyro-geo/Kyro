"""NF-05 and BR-12: credits are exact, whatever is retried, fails or happens at once."""

from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest
from psycopg import errors
from psycopg.rows import dict_row
from seed import Account, create_user, insert

Connection = psycopg.Connection[Any]


class Ledger:
    """Calls the functions as the role of the server's jobs."""

    def __init__(self, connection: Connection, account: Account) -> None:
        self.connection = connection
        self.account = account
        connection.execute("set role service_role")

    def call(self, function: str, *values: object) -> list[dict[str, Any]]:
        marks = ", ".join(["%s"] * len(values))
        with self.connection.cursor(row_factory=dict_row) as cursor:
            cursor.execute(f"select * from private.{function}({marks})", values)  # noqa: S608
            return cursor.fetchall()

    def grant(self, kind: str, credits: int, days: float = 30, key: str | None = None) -> UUID:
        start = datetime.now(UTC) - timedelta(days=60)
        end = datetime.now(UTC) + timedelta(days=days)
        user = self.account.user_id
        [row] = self.call("grant_credits", user, kind, credits, start, end, key or str(uuid4()))
        identifier: UUID = row["id"]
        return identifier

    def reserve(
        self, action: str = "rewrite_section", quantity: int = 1, key: str | None = None
    ) -> UUID | None:
        user, brand = self.account.user_id, self.account.brand_id
        rows = self.call("reserve_credits", user, brand, action, quantity, key or str(uuid4()))
        return rows[0]["id"] if rows else None

    def available(self) -> int:
        [row] = self.call("available_credits", self.account.user_id)
        number: int = row["available_credits"]
        return number

    def remaining(self, grant: UUID) -> int:
        row = self.connection.execute(
            "select remaining, (select sum(amount) from credit_entries where grant_id = g.id) "
            "from credit_grants g where id = %s",
            (grant,),
        ).fetchone()
        assert row is not None
        assert row[0] == row[1], "the balance must equal the sum of its entries"
        number: int = row[0]
        return number


def new_account(connection: Connection) -> Account:
    user_id = create_user(connection)
    return Account(user_id, insert(connection, "brands", user_id=user_id, domain="shop.example"))


@pytest.fixture
def ledger(connection: Connection) -> Ledger:
    return Ledger(connection, new_account(connection))


def expire(ledger: Ledger, grant: UUID) -> None:
    """Move a grant into the past, which only this test may do."""
    ledger.connection.execute("reset role")
    ledger.connection.execute("alter table credit_grants disable trigger user")
    ledger.connection.execute(
        "update credit_grants set expires_at = now() - interval '1 second' where id = %s", (grant,)
    )
    ledger.connection.execute("alter table credit_grants enable trigger user")
    ledger.connection.execute("set role service_role")


def test_reserve_charge_and_refund(ledger: Ledger) -> None:
    grant = ledger.grant("monthly", 20)
    reservation = ledger.reserve("article")
    assert ledger.remaining(grant) == ledger.available() == 17
    ledger.call("charge_credits", reservation)
    assert ledger.remaining(grant) == 17
    ledger.call("refund_credits", reservation, "every edit rejected")
    assert ledger.remaining(grant) == 20


def test_release_after_a_failure(ledger: Ledger) -> None:
    grant = ledger.grant("monthly", 20)
    ledger.call("release_credits", ledger.reserve("article"), "provider failed")
    assert ledger.remaining(grant) == 20


def test_retries_change_nothing(ledger: Ledger) -> None:
    grants = {ledger.grant("monthly", 20, key="month") for _ in range(3)}
    assert len(grants) == 1
    assert ledger.available() == 20
    reservations = {ledger.reserve("article", key="job") for _ in range(100)}
    assert len(reservations) == 1
    [reservation] = reservations
    for _ in range(3):
        ledger.call("charge_credits", reservation)
    assert ledger.available() == 17
    assert ledger.reserve("article", key="job") == reservation
    for _ in range(3):
        ledger.call("refund_credits", reservation, "rejected")
    assert ledger.available() == 20

    released = ledger.reserve("article")
    for _ in range(3):
        ledger.call("release_credits", released, "failed")
    assert ledger.available() == 20


def test_a_key_cannot_be_used_for_something_else(ledger: Ledger) -> None:
    ledger.grant("monthly", 20, key="month")
    ledger.reserve("article", key="job")
    with pytest.raises(errors.UniqueViolation), ledger.connection.transaction():
        ledger.reserve("rewrite_section", key="job")
    with pytest.raises(errors.UniqueViolation), ledger.connection.transaction():
        ledger.grant("monthly", 60, key="month")


def test_settled_reservations_stay_settled(ledger: Ledger) -> None:
    ledger.grant("monthly", 20)
    charged, released = ledger.reserve(), ledger.reserve()
    ledger.call("charge_credits", charged)
    ledger.call("release_credits", released, "failed")
    for function, values in (
        ("release_credits", (charged, "late")),
        ("charge_credits", (released,)),
        ("refund_credits", (released, "late")),
    ):
        with (
            pytest.raises(errors.ObjectNotInPrerequisiteState),
            ledger.connection.transaction(),
        ):
            ledger.call(function, *values)
    assert ledger.available() == 18


def test_blocked_when_the_balance_is_too_low(ledger: Ledger) -> None:
    assert ledger.reserve() is None
    ledger.grant("monthly", 5)
    assert ledger.reserve("article") is not None
    assert ledger.reserve("article") is None
    assert ledger.reserve("rewrite_section") is not None
    assert ledger.available() == 0
    assert ledger.reserve("offsite_draft") is not None, "free actions need no balance"


def test_monthly_first_then_top_ups_by_expiry(ledger: Ledger) -> None:
    late = ledger.grant("top_up", 10, days=300)
    soon = ledger.grant("top_up", 10, days=5)
    monthly = ledger.grant("monthly", 5, days=20)
    ledger.call("charge_credits", ledger.reserve("rewrite_section", 4))
    assert [ledger.remaining(grant) for grant in (monthly, soon, late)] == [0, 7, 10]
    ledger.call("charge_credits", ledger.reserve("rewrite_section", 4))
    assert [ledger.remaining(grant) for grant in (monthly, soon, late)] == [0, 0, 9]


def test_a_charge_moves_to_monthly_credits_that_became_free(ledger: Ledger) -> None:
    monthly = ledger.grant("monthly", 2)
    top_up = ledger.grant("top_up", 10, days=300)
    first, second = ledger.reserve(), ledger.reserve()
    ledger.call("release_credits", first, "failed")
    ledger.call("charge_credits", second)
    assert [ledger.remaining(monthly), ledger.remaining(top_up)] == [0, 10]


def test_credits_that_expire_while_reserved_still_pay(ledger: Ledger) -> None:
    old = ledger.grant("monthly", 3)
    reservation = ledger.reserve("article")
    expire(ledger, old)
    new = ledger.grant("monthly", 20)
    ledger.call("charge_credits", reservation)
    assert [ledger.remaining(old), ledger.remaining(new)] == [0, 20]


def test_expired_credits_cannot_be_spent(ledger: Ledger) -> None:
    expire(ledger, ledger.grant("monthly", 20))
    assert ledger.available() == 0
    assert ledger.reserve() is None


def test_a_batch_is_charged_for_what_was_delivered(ledger: Ledger) -> None:
    ledger.grant("monthly", 60)
    batch = ledger.reserve("page_builder_page", 20)
    assert ledger.available() == 20
    for _ in range(2):
        ledger.call("charge_credits", batch, 15)
    assert ledger.available() == 30
    ledger.call("refund_credits", batch, "rejected")
    assert ledger.available() == 60


def test_the_job_frees_abandoned_reservations(ledger: Ledger) -> None:
    ledger.grant("monthly", 20)
    user, brand = ledger.account.user_id, ledger.account.brand_id
    ledger.call("reserve_credits", user, brand, "article", 1, "crashed", timedelta(0))
    ledger.reserve("article")
    assert ledger.call("release_expired_reservations")[0]["release_expired_reservations"] == 1
    assert ledger.available() == 17


def test_another_accounts_brand_is_refused(ledger: Ledger) -> None:
    ledger.grant("monthly", 20)
    ledger.connection.execute("reset role")
    other = new_account(ledger.connection)
    with pytest.raises(errors.NoDataFound):
        ledger.call("reserve_credits", ledger.account.user_id, other.brand_id, "article", 1, "x")


@pytest.mark.parametrize("role", ["service_role", "postgres"])
@pytest.mark.parametrize(
    "statement",
    [
        "update credit_entries set amount = 100",
        "delete from credit_entries",
        "truncate credit_entries",
        "update credit_grants set remaining = credits",
        "update credit_grants set credits = 1000",
        "delete from credit_grants",
        "delete from credit_reservations",
        "update credit_reservations set credits = 0",
        "update credit_reservations set state = 'reserved', settled_at = null, "
        "charged_credits = null",
    ],
)
def test_nobody_rewrites_the_ledger(ledger: Ledger, role: str, statement: str) -> None:
    ledger.grant("monthly", 20)
    ledger.call("charge_credits", ledger.reserve())
    ledger.connection.execute(f"set role {role}")
    with pytest.raises((errors.InsufficientPrivilege, errors.RestrictViolation)):
        ledger.connection.execute(statement)


def test_a_wrong_entry_cannot_make_a_balance_negative(ledger: Ledger) -> None:
    grant = ledger.grant("monthly", 1)
    reservation = ledger.reserve("suggest_metadata")
    ledger.connection.execute("reset role")
    with pytest.raises(errors.CheckViolation):
        insert(
            ledger.connection,
            "credit_entries",
            user_id=ledger.account.user_id,
            grant_id=grant,
            reservation_id=reservation,
            kind="charge",
            amount=-1,
        )


def test_customers_cannot_call_the_functions(ledger: Ledger) -> None:
    ledger.connection.execute("set role kyro_user")
    with pytest.raises(errors.InsufficientPrivilege):
        ledger.grant("monthly", 1000)


def test_allowance(ledger: Ledger) -> None:
    today = datetime.now(UTC).date()
    user = ledger.account.user_id

    def use(key: str, scope: str = "brand", limit: int | None = 2) -> bool:
        [row] = ledger.call("use_allowance", user, "scans", scope, today, 1, limit, key)
        allowed: bool = row["use_allowance"]
        return allowed

    assert [use("a"), use("a"), use("b"), use("c")] == [True, True, True, False]
    assert use("a"), "a retry is allowed although the limit is reached"
    assert use("d", scope="other brand")
    assert use("e", limit=None)
    ledger.call("release_allowance", user, "scans", "a")
    ledger.call("release_allowance", user, "scans", "e")
    assert [use("f"), use("g")] == [True, False]


# At the same time --------------------------------------------------------------------------


@pytest.fixture
def committed(database_url: str) -> Iterator[Account]:
    """An account that other connections can see."""
    with psycopg.connect(database_url) as connection:
        account = new_account(connection)
    yield account
    with psycopg.connect(database_url) as connection:
        connection.execute("delete from auth.users where id = %s", (account.user_id,))


def at_once(database_url: str, account: Account, work: Any, times: int) -> list[Any]:
    def run(number: int) -> Any:
        with psycopg.connect(database_url) as connection:
            return work(Ledger(connection, account), number)

    with ThreadPoolExecutor(max_workers=12) as pool:
        return list(pool.map(run, range(times)))


def test_concurrent_reservations_never_overspend(database_url: str, committed: Account) -> None:
    at_once(database_url, committed, lambda ledger, _: ledger.grant("monthly", 7), 1)
    results = at_once(database_url, committed, lambda ledger, _: ledger.reserve(), 40)
    assert len([result for result in results if result]) == 3
    assert at_once(database_url, committed, lambda ledger, _: ledger.available(), 1) == [1]


def test_concurrent_retries_charge_once(database_url: str, committed: Account) -> None:
    """NF-05: 100 retries of the whole job."""
    grants = at_once(
        database_url, committed, lambda ledger, _: ledger.grant("monthly", 20, key="month"), 12
    )
    assert len(set(grants)) == 1

    def job(ledger: Ledger, _: int) -> UUID | None:
        reservation = ledger.reserve("article", key="job")
        ledger.call("charge_credits", reservation)
        return reservation

    assert len(set(at_once(database_url, committed, job, 100))) == 1
    assert at_once(database_url, committed, lambda ledger, _: ledger.available(), 1) == [17]


def test_charge_and_release_at_once_settle_one_way(database_url: str, committed: Account) -> None:
    at_once(database_url, committed, lambda ledger, _: ledger.grant("monthly", 60), 1)

    def race(ledger: Ledger, number: int) -> str:
        reservation = ledger.reserve("article", key=f"job {number // 2}")
        ledger.connection.commit()
        try:
            if number % 2:
                ledger.call("charge_credits", reservation)
                return "charged"
            ledger.call("release_credits", reservation, "failed")
            return "released"
        except errors.ObjectNotInPrerequisiteState:
            ledger.connection.rollback()
            return "refused"

    results = at_once(database_url, committed, race, 40)
    assert results.count("refused") == 20
    [available] = at_once(database_url, committed, lambda ledger, _: ledger.available(), 1)
    assert available == 60 - 3 * results.count("charged")


def test_concurrent_use_stays_inside_the_allowance(database_url: str, committed: Account) -> None:
    today = datetime.now(UTC).date()

    def use(ledger: Ledger, number: int) -> bool:
        user = ledger.account.user_id
        [row] = ledger.call("use_allowance", user, "scans", "", today, 1, 5, str(number))
        allowed: bool = row["use_allowance"]
        return allowed

    assert at_once(database_url, committed, use, 40).count(True) == 5
