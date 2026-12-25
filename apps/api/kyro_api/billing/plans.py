"""The trial, and what a plan change does to brands and questions (FR-10.6, FR-10.15, BR-47, BR-48,
BR-52, Algorithm 15, D-076).

Nothing is ever deleted here. A plan with fewer brands archives the extra ones with their history,
and a plan with fewer questions pauses the newest ones. Both are marked "plan_limit", so a later
upgrade brings them back, and nothing the owner archived or paused is touched.

`reconcile` reads the plan in force from the entitlement service and makes the account fit it. It
is idempotent: the webhook handlers call it after each subscription change, and the hourly sweep
calls it after a trial, a cancelled period or a grace period ends.
"""

import hashlib
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import psycopg
import structlog

from kyro_api import entitlements

log = structlog.stdlib.get_logger(__name__)
Connection = psycopg.Connection[Any]
TRIAL_PLAN = "starter"
# D-113: how many websites one account that never paid can use up the free scan of. Without it, one
# person could go through other people's websites and leave their owners without a free scan.
FREE_SCAN_WEBSITES = 3


def _claim(value: str) -> str:
    return hashlib.sha256(value.strip().lower().encode()).hexdigest()


def start_trial(connection: Connection, user_id: UUID, domain: str, *, now: datetime) -> bool:
    """BR-48, D-076: the account's first brand starts one 14-day Starter trial, unless the address
    or the domain had one before. Call it in the transaction that creates the brand, under the
    account's lock, before the brand row exists. True when the trial started."""
    if connection.info.transaction_status != psycopg.pq.TransactionStatus.INTRANS:
        raise RuntimeError("start the trial in the transaction that creates the brand")
    first = connection.execute(
        "select not exists (select from brands where user_id = %(u)s) "
        "and not exists (select from subscriptions where user_id = %(u)s), "
        "(select email from auth.users where id = %(u)s)",
        {"u": user_id},
    ).fetchone()
    if first is None or not first[0] or not first[1]:
        return False
    claims = [("trial_email", _claim(first[1])), ("trial_domain", _claim(domain))]
    taken = connection.execute(
        "select count(*) from one_time_claims where (kind, value_hash) in ((%s, %s), (%s, %s))",
        (*claims[0], *claims[1]),
    ).fetchone()
    if taken and taken[0]:
        log.info("trial_refused_repeat")
        return False
    days = connection.execute(
        "select trial_days from plans where id = %s", (TRIAL_PLAN,)
    ).fetchone()
    if not days or days[0] <= 0:
        return False
    try:
        with connection.transaction():  # Another request may claim the same domain right now.
            for kind, value in claims:
                connection.execute(
                    "insert into one_time_claims (kind, value_hash) values (%s, %s)", (kind, value)
                )
            end = now + timedelta(days=days[0])
            connection.execute(
                "insert into subscriptions (user_id, plan_id, status, current_period_start, "
                "current_period_end, trial_end) values (%s, %s, 'trialing', %s, %s, %s)",
                (user_id, TRIAL_PLAN, now, end, end),
            )
    except psycopg.errors.UniqueViolation:
        return False
    log.info("trial_started", days=days[0])
    return True


def release_free_scans(connection: Connection, user_id: UUID, brand_ids: list[UUID]) -> None:
    """ "Back" in setup replaced these brands. A website of which no page was read has not had its
    free scan, so a mistyped address, or somebody else's, is free again for its owner."""
    rows = connection.execute(
        "select distinct b.domain from brands b where b.id = any(%s) and b.user_id = %s "
        "and not exists (select from page_diagnostics d join crawls c on c.id = d.crawl_id "
        "  join brands o on o.id = c.brand_id where o.domain = b.domain) "
        # Another account added it too, so the claim may be that account's.
        "and not exists (select from brands o where o.domain = b.domain and o.user_id <> %s)",
        (brand_ids, user_id, user_id),
    ).fetchall()
    connection.execute(
        "delete from one_time_claims where kind = 'free_scan_domain' and value_hash = any(%s)",
        ([_claim(row[0]) for row in rows],),
    )


def claim_free_scan(connection: Connection, user_id: UUID, domain: str) -> tuple[str, str] | None:
    """BR-51, D-113: one website gets one free scan, whichever account asks. The account that had it
    may come back to the same website ("Back" in setup). Call it under the account's lock, before
    the brand row exists. None when the scan may start, otherwise the reason (code, message)."""
    scanned = connection.execute(
        "select count(distinct b.domain) from brands b join crawls c on c.brand_id = b.id "
        "join page_diagnostics d on d.crawl_id = c.id where b.user_id = %s and b.domain <> %s",
        (user_id, domain),
    ).fetchone()
    if scanned and scanned[0] >= FREE_SCAN_WEBSITES:
        log.info("free_scan_refused_many")
        return "free_scans_used", (
            f"A free account can scan {FREE_SCAN_WEBSITES} websites. A paid plan can scan more."
        )
    if connection.execute(
        "insert into one_time_claims (kind, value_hash) values ('free_scan_domain', %s) "
        "on conflict do nothing returning 1",
        (_claim(domain),),
    ).fetchone():
        return None
    own = connection.execute(
        "select exists (select from brands where user_id = %s and domain = %s)", (user_id, domain)
    ).fetchone()
    if own and own[0]:
        return None
    log.info("free_scan_refused_repeat")
    return "free_scan_used", (
        "This website already had its free scan. A paid plan can scan it again."
    )


@dataclass(frozen=True)
class Reconciled:
    archived: int = 0
    restored: int = 0
    paused: int = 0
    resumed: int = 0


def _fit_brands(connection: Connection, user_id: UUID, limit: int | None,
                keep: UUID | None) -> tuple[int, int]:  # fmt: skip
    live = connection.execute(
        "select id from brands where user_id = %s and archived_at is null "
        "order by id = %s desc, status = 'active' desc, created_at, id",
        (user_id, keep),
    ).fetchall()
    if limit is not None and len(live) > limit:
        extra = [row[0] for row in live[limit:]]
        connection.execute(
            "update brands set status = 'archived', archived_at = now(), "
            "archive_reason = 'plan_limit' where id = any(%s)",
            (extra,),
        )
        return len(extra), 0
    room = None if limit is None else limit - len(live)
    if room == 0:
        return 0, 0
    # Most recently archived first: the brands the owner used last. A domain that is live again
    # under another brand stays archived (one live brand per domain).
    rows = connection.execute(
        "select b.id from brands b where b.user_id = %s and b.archive_reason = 'plan_limit' "
        "and not exists (select from brands o where o.user_id = b.user_id "
        "and o.domain = b.domain and o.archived_at is null) "
        "order by b.archived_at desc, b.id limit %s",
        (user_id, room),
    ).fetchall()
    restored = [row[0] for row in rows]
    if restored:
        connection.execute(
            "update brands set archived_at = null, archive_reason = null, "
            # Back to where it was: measured, or still in setup (where edits stay open).
            "status = case when exists (select from probe_runs r where r.brand_id = brands.id) "
            "then 'active' else 'setup' end where id = any(%s)",
            (restored,),
        )
    return 0, len(restored)


_COUNTED = """
from prompts p join brands b on b.id = p.brand_id
where b.user_id = %(u)s and b.archived_at is null"""
_USED = "select count(*)" + _COUNTED + " and p.status in ('suggested', 'active')"
# Newest first (Algorithm 15, step 4).
_PAUSE = (
    "update prompts set status = 'paused', pause_reason = 'plan_limit' where id in ("  # noqa: S608
    "select p.id" + _COUNTED + " and p.status in ('suggested', 'active') "
    "order by coalesce(p.activated_at, p.created_at) desc, p.id desc limit %(n)s)"
)
# A question that was never activated returns as a suggestion, not as a question to ask.
_RESUME = (
    "update prompts set pause_reason = null, "  # noqa: S608 - fixed text
    # A question that was only tested so far (D-118) starts to count in a full week (BR-22).
    "weekly_from = case when weekly_from is not null and not exists (select from probe_runs r "
    "where r.prompt_id = prompts.id and r.spot_check_id is null) then greatest(weekly_from, "
    "(select (date_trunc('week', now() at time zone f.timezone) + interval '7 days')::date "
    "from brands b join profiles f on f.id = b.user_id where b.id = prompts.brand_id)) "
    "else weekly_from end, "
    "status = case when activated_at is null then 'suggested' else 'active' end where id in ("
    "select p.id" + _COUNTED + " and p.status = 'paused' and p.pause_reason = 'plan_limit' "
    "order by coalesce(p.activated_at, p.created_at), p.id limit %(n)s)"
)


def _fit_questions(connection: Connection, user_id: UUID, limit: int | None) -> tuple[int, int]:
    row = connection.execute(_USED, {"u": user_id}).fetchone()
    used = row[0] if row else 0
    if limit is not None and used > limit:
        return connection.execute(_PAUSE, {"u": user_id, "n": used - limit}).rowcount, 0
    room = None if limit is None else limit - used
    if room == 0:
        return 0, 0
    return 0, connection.execute(_RESUME, {"u": user_id, "n": room}).rowcount


def reconcile(
    connection: Connection, user_id: UUID, *, keep_brand: UUID | None = None,
    now: datetime | None = None,
) -> Reconciled:  # fmt: skip
    """Makes brands and questions fit the plan in force. `keep_brand` is the brand that stays live
    when brands must be archived (the one the owner was using); else the oldest active one."""
    if not connection.autocommit:
        raise RuntimeError("reconcile needs an autocommit connection")
    with connection.transaction():
        # The same lock order as brands.py: the account's question pool, then the account.
        connection.execute(
            "select pg_advisory_xact_lock(hashtextextended('questions:' || %s, 0))",
            (str(user_id),),
        )
        connection.execute("select private.lock_account(%s)", (user_id,))
        rights = entitlements.load(connection, user_id, now=now)
        archived, restored = _fit_brands(connection, user_id, rights.limit("brands"), keep_brand)
        paused, resumed = _fit_questions(connection, user_id, rights.limit("questions"))
    result = Reconciled(archived, restored, paused, resumed)
    if result != Reconciled():
        log.info("plan_limits_applied", plan=rights.plan.id, **result.__dict__)
    return result


_DUE = """
(status = 'trialing' and trial_end <= %(now)s)
or (cancel_at_period_end and current_period_end <= %(now)s)
or (status = 'past_due' and past_due_since + %(grace)s <= %(now)s)
or (status = 'active' and current_period_end + %(grace)s <= %(now)s)"""
_CANDIDATES = (
    "select user_id from subscriptions "  # noqa: S608 - fixed text
    "where status <> 'ended' and (" + _DUE + ") union "
    "select user_id from subscription_add_ons "
    "where status <> 'ended' and current_period_end + %(grace)s <= %(now)s"
)
# Extra questions that were removed, or not paid again, end with their period (FR-10.16), after
# the same grace as a plan, so a renewal event that comes late never pauses paid questions.
_END_ADD_ONS = (
    "update subscription_add_ons set status = 'ended' where user_id = %(user)s "
    "and status <> 'ended' and current_period_end + %(grace)s <= %(now)s returning id"
)
_END = (
    "update subscriptions set status = 'ended' "  # noqa: S608 - fixed text
    "where user_id = %(user)s and status <> 'ended' and (" + _DUE + ") returning id"
)


def sweep(connection: Connection, *, now: datetime | None = None) -> int:
    """Hourly. Ends trials, cancelled periods and grace periods that are over, and fits each of
    those accounts to Free. The entitlement service already treats them as Free from the exact
    moment (BR-48, BR-52); this records it and pauses what Free does not include.

    Each account is ended and fitted in one transaction, so a crash or an error leaves it for the
    next run instead of ending it without pausing anything. One account's error does not stop the
    others. Lock order, as in the webhook handlers: the subscription row, the question pool, then
    the account."""
    now = now or datetime.now(UTC)
    values = {"now": now, "grace": entitlements.GRACE}
    users = [row[0] for row in connection.execute(_CANDIDATES, values).fetchall()]
    ended = 0
    for user_id in sorted(users):
        try:
            with connection.transaction():
                mine = values | {"user": user_id}
                changed = bool(connection.execute(_END, mine).fetchall())
                changed |= bool(connection.execute(_END_ADD_ONS, mine).fetchall())
                if changed:
                    reconcile(connection, user_id, now=now)
                    ended += 1
        except LookupError:
            continue  # Deleted in the meantime.
        except Exception:  # Logged; the account is tried again next hour.
            log.exception("subscription_sweep_failed", user_id=str(user_id))
    if ended:
        log.info("subscriptions_ended", count=ended)
    return ended
