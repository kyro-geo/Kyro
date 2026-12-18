"""Credits for AI writing: reserved, charged only on delivery, released on failure (FR-10.7, BR-12).

Built on the ledger functions of D-017 and D-026, which lock the account and keep every balance
exact. This module adds what the database cannot know:

- the monthly allowance of the plan in force, granted once per cycle and never rolled over;
- the feature that each action needs, checked before anything is reserved (BR-46);
- one generation per reservation at a time, so that retries never call a provider twice;
- the charge in the same transaction that saves the result, so a result is never kept unpaid and a
  charge is never made without a result.

Measuring never uses credits (BR-7).
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
from typing import Any
from uuid import UUID

import psycopg
import structlog
from psycopg.rows import class_row

from kyro_api.db import only_one
from kyro_api.entitlements import Entitlements
from kyro_api.errors import problem

log = structlog.stdlib.get_logger(__name__)
HOLD = timedelta(hours=1)  # Longer than any generation may take; the job releases it after.
HOLD_PER_UNIT = timedelta(minutes=5)  # More for a batch, such as a Page Builder run.
TOP_UP = "credits_10"

# The feature that each priced action needs (Table 3.3). JSON-LD and FAQ belong to Improve Pages.
FEATURES = {
    "rewrite_section": "improve_fixes",
    "faq": "improve_fixes",
    "json_ld": "improve_fixes",
    "suggest_metadata": "improve_fixes",
    "article": "blog_writer",
    "article_refresh": "blog_writer",
    "page_builder_page": "page_builder",
}

Connection = psycopg.Connection[Any]


@dataclass(frozen=True)
class Reservation:
    id: UUID
    user_id: UUID
    brand_id: UUID | None
    action: str
    quantity: int
    credits: int
    charged_credits: int | None
    state: str


@dataclass(frozen=True)
class Delivered[T]:
    reservation: Reservation
    result: T


class GenerationInProgressError(Exception):
    """Another request is generating for this reservation. The API answers 409."""


class ReservationSettledError(Exception):
    """This key was already delivered, refunded or released. Show the saved result, or start a
    new attempt with a new key."""

    def __init__(self, reservation: Reservation) -> None:
        super().__init__(reservation.state)
        self.reservation = reservation


class NothingDeliveredError(ValueError):
    """`save` delivered nothing: the credits were released, not charged."""


def _autocommit(connection: Connection) -> None:
    # Each step must count for every other request at once, and charge_credits needs READ
    # COMMITTED (private.lock_account).
    if not connection.autocommit:
        raise RuntimeError("the credit service needs an autocommit connection")


def _reservation(connection: Connection, query: str, values: tuple[Any, ...]) -> Reservation | None:
    with connection.cursor(row_factory=class_row(Reservation)) as cursor:
        columns = "id, user_id, brand_id, action, quantity, credits, charged_credits, state"
        statement = f"select {columns} from {query}"  # noqa: S608 - callers pass fixed text
        return cursor.execute(statement, values).fetchone()


def ensure_monthly_credits(connection: Connection, rights: Entitlements) -> None:
    """Grants the plan's credits for the current cycle, once. They expire when the cycle ends, so
    unused credits do not roll over (FR-10.15: yearly plans also get them every month)."""
    _autocommit(connection)
    amount = rights.limit("credits_month") or 0
    # During grace the month is not paid yet: credits already granted stay, no new ones (D-033).
    if amount <= 0 or rights.source == "grace":
        return
    cycle = rights.cycle
    # Never past the end of the trial or the paid period: what follows has its own grant.
    expires = cycle.end
    if rights.paid_until and cycle.start < rights.paid_until < expires:
        expires = rights.paid_until
    # One grant per plan and cycle: an upgrade adds the new plan's credits at once (FR-10.6).
    key = f"monthly:{rights.plan.id}:{cycle.start.isoformat()}"
    if expires <= rights.now:
        return  # Rights read before a boundary: this cycle is already over.
    with connection.transaction():
        connection.execute("select private.lock_account(%s)", (rights.user_id,))
        known = connection.execute(
            "select from credit_grants where user_id = %s and idempotency_key = %s",
            (rights.user_id, key),
        ).fetchone()
        if known is not None:
            return
        # A live allowance for this cycle that is at least as large already covers it: rights read
        # before an upgrade committed must not replace the bigger grant (D-034).
        covered = connection.execute(
            "select from credit_grants where user_id = %s and kind = 'monthly' "
            "and valid_from = %s and credits >= %s and revoked_at is null and expires_at > now()",
            (rights.user_id, cycle.start, amount),
        ).fetchone()
        if covered is not None:
            return
        row = connection.execute(
            "select id from private.grant_credits(%s, 'monthly', %s, %s, %s, %s)",
            (rights.user_id, amount, cycle.start, expires, key),
        ).fetchone()
        assert row is not None  # noqa: S101 - the function returns the grant
        # A new allowance replaces the one before it (a trial that became paid, an upgrade, an
        # early renewal), so two months' credits are never live at once. Only earlier cycles, or
        # a smaller grant in this cycle: a request with stale rights must never end a later or a
        # bigger allowance. Credits held by a reservation in a replaced grant can still be charged
        # (D-026).
        for (old,) in connection.execute(
            "select id from credit_grants where user_id = %s and kind = 'monthly' and id <> %s "
            "and (valid_from < %s or (valid_from = %s and credits < %s)) "
            "and revoked_at is null and expires_at > now()",
            (rights.user_id, row[0], cycle.start, cycle.start, amount),
        ).fetchall():
            connection.execute("select from private.revoke_grant(%s)", (old,))


def _no_credits(rights: Entitlements) -> Exception:
    monthly = rights.limit("credits_month") or 0
    bigger = next(
        (
            p
            for p in rights.catalog
            if p.rank > rights.plan.rank and (p.limits.get("credits_month") or 0) > monthly
        ),
        None,
    )
    offers = []
    # Top-ups are for paid plans only (FR-10.16): not during a trial or an unpaid grace period.
    top_up = rights.plan.rank > 0 and rights.source == "subscription"
    if top_up:
        offers.append("buy 10 credits")
    if bigger:
        offers.append(f"move to {bigger.name}")
    message = "You have used your credits for this month."
    if offers:
        message += " To continue, " + " or ".join(offers) + "."
    return problem(
        402,
        "no_credits",
        message,
        required_plan=bigger.id if bigger else None,
        required_add_on=TOP_UP if top_up else None,
    )


def reserve(
    connection: Connection,
    rights: Entitlements,
    *,
    brand_id: UUID,
    action: str,
    quantity: int,
    key: str,
    hold: timedelta = HOLD,
) -> Reservation:
    """Holds the price of the action. 402 when the plan lacks the feature or the credits are gone.
    A retry with the same key returns the first reservation, in whatever state it is."""
    _autocommit(connection)
    rights.require(FEATURES[action])
    ensure_monthly_credits(connection, rights)
    try:
        found = _reservation(
            connection,
            "private.reserve_credits(%s, %s, %s, %s, %s, %s)",
            (rights.user_id, brand_id, action, quantity, key, hold),
        )
    except psycopg.errors.UniqueViolation:
        raise problem(
            409, "key_reused", "This request was already used for something else."
        ) from None
    except psycopg.errors.NoDataFound:
        raise problem(404, "brand_not_found", "We can't find this brand.") from None
    if found is None:
        raise _no_credits(rights)
    return found


def _current(connection: Connection, reservation_id: UUID) -> Reservation:
    found = _reservation(connection, "credit_reservations where id = %s", (reservation_id,))
    if found is None:
        raise LookupError("no such reservation")
    return found


def charge(
    connection: Connection, reservation_id: UUID, delivered: int | None = None
) -> Reservation:
    """Call inside the transaction that saves the result."""
    found = _reservation(connection, "private.charge_credits(%s, %s)", (reservation_id, delivered))
    assert found is not None  # noqa: S101 - the function returns the row or raises
    return found


def release(connection: Connection, reservation_id: UUID, reason: str) -> Reservation:
    found = _reservation(connection, "private.release_credits(%s, %s)", (reservation_id, reason))
    assert found is not None  # noqa: S101
    return found


def refund(connection: Connection, reservation_id: UUID, reason: str) -> Reservation:
    """The user rejected every edit of a delivered result (BR-12). Safe to repeat."""
    _autocommit(connection)
    found = _reservation(connection, "private.refund_credits(%s, %s)", (reservation_id, reason))
    assert found is not None  # noqa: S101
    log.info("credits_refunded", reservation_id=str(reservation_id), reason=reason)
    return found


def release_expired(connection: Connection, batch: int = 50) -> int:
    """For the job: frees what crashed workers left behind. Returns how many it released."""
    _autocommit(connection)
    total = 0
    while True:
        row = connection.execute(
            "select private.release_expired_reservations(%s)", (batch,)
        ).fetchone()
        released = row[0] if row else 0
        total += released
        if released < batch:
            return total


def run_metered[T](
    connection: Connection,
    rights: Entitlements,
    *,
    brand_id: UUID,
    action: str,
    quantity: int,
    key: str,
    generate: Callable[[], T],
    save: Callable[[Connection, T], int | None],
) -> Delivered[T]:
    """Reserve, generate, then save and charge together. `save` returns how many units were
    delivered (None for all). Any failure releases the credits and is raised again."""
    hold = HOLD + HOLD_PER_UNIT * quantity
    reservation = reserve(
        connection, rights, brand_id=brand_id, action=action, quantity=quantity, key=key, hold=hold
    )
    with only_one(connection, reservation.id) as mine:
        if not mine:
            raise GenerationInProgressError
        # Again under the lock: the request that held it may have settled it.
        reservation = _current(connection, reservation.id)
        if reservation.state != "reserved":
            raise ReservationSettledError(reservation)
        try:
            result = generate()
        except BaseException:
            release(connection, reservation.id, "generation_failed")
            raise
        try:
            with connection.transaction():
                delivered = save(connection, result)
                if delivered == 0:
                    raise NothingDeliveredError(
                        "nothing was delivered; release instead of charging"
                    )
                charged = charge(connection, reservation.id, delivered)
        except psycopg.errors.ObjectNotInPrerequisiteState:
            # The hold ran out and the job released it: nothing is kept and nothing is charged.
            # If the error came from elsewhere in `save`, the credits are still held: free them.
            release(connection, reservation.id, "not_saved")
            log.warning("generation_outlived_its_hold", action=action)
            raise problem(
                409, "generation_expired", "This took too long and was not charged. Try again."
            ) from None
        except BaseException:
            release(connection, reservation.id, "not_saved")
            raise
    log.info("credits_charged", action=action, credits=charged.charged_credits, quantity=quantity)
    return Delivered(charged, result)
