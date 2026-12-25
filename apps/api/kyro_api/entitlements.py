"""The one place that decides what an account may do (BR-46, Algorithm 14, FR-10.2, FR-10.14).

Every value comes from the database: the plans table (changed only by a migration), the account's
subscription and add-ons, and overrides that the team sets for one account. A refused feature or a
limit that a bigger plan would allow is HTTP 402 with the cheapest plan that allows it. A limit that
no plan raises, such as the fair-use caps of BR-44, is HTTP 429. The web app only mirrors these
decisions (D-033).
"""

import calendar
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Any, Literal
from uuid import UUID

import psycopg
import structlog
from fastapi import Depends
from psycopg.pq import TransactionStatus

from kyro_api.auth import CurrentUser
from kyro_api.db import Database
from kyro_api.errors import problem

log = structlog.stdlib.get_logger(__name__)

GRACE = timedelta(days=7)  # BR-52: a failed payment keeps the plan for 7 days.
FREE = "free"

Source = Literal["free", "trial", "subscription", "grace"]
# Nothing was paid, so BR-51 and the human check apply (D-113).
FREE_SCAN: tuple[Source, ...] = ("free", "trial")
FeatureValue = bool | str

# A feature is off, on in part ("snapshot" or "view" on Free), or on in full.
PART = "part"
FULL = "full"
_LEVELS: dict[FeatureValue, int] = {False: 0, "view": 1, "snapshot": 1, "full": 2, True: 2}
_NEEDED = {PART: 1, FULL: 2}

# What a limit counts, for the message. Counted limits end in their period.
_NOUNS = {
    "brands": "brands",
    "competitors_per_brand": "competitors for each brand",
    "questions": "tracked questions",
    "spot_checks_month": "spot-checks a month",
    "pages_per_scan": "pages in each scan",
    "scans_per_brand_day": "website scans a day",
    "refreshes_per_section_day": "competitor refreshes a day",
    "credits_month": "credits a month",
    "offsite_drafts_month": "Off-Site drafts a month",
    "offsite_gaps_shown": "citation gaps",
    "keyword_rows": "keyword rows",
    "page_builder_batch": "pages in a Page Builder batch",
    "reddit_drafts_per_brand_day": "Reddit drafts a day",
    "assistant_messages_day": "assistant messages a day",
    "accuracy_judgments_per_brand_week": "accuracy checks a week",
    "first_runs_month": "first runs of new questions a month",
}


# Limits that a paid plan can raise with an add-on (FR-10.16).
_ADD_ONS = {"questions": ("questions_25", "Add extra questions in Plan & billing.")}


@dataclass(frozen=True)
class Plan:
    id: str
    name: str
    rank: int
    engines: tuple[str, ...]
    limits: Mapping[str, int | None]
    features: Mapping[str, FeatureValue]


@dataclass(frozen=True)
class Cycle:
    """One month of usage: [start, end). Annual plans also have monthly cycles (FR-10.15)."""

    start: datetime
    end: datetime


def _add_months(anchor: datetime, months: int) -> datetime:
    """The same day and time `months` later, or the last day of a shorter month."""
    total = anchor.month - 1 + months
    year, month = anchor.year + total // 12, total % 12 + 1
    day = min(anchor.day, calendar.monthrange(year, month)[1])
    return anchor.replace(year=year, month=month, day=day)


def month_cycle(anchor: datetime, now: datetime) -> Cycle:
    """The monthly cycle that contains `now`, counted from `anchor` (the billing date) in UTC."""
    anchor, now = anchor.astimezone(UTC), now.astimezone(UTC)
    months = max(0, (now.year - anchor.year) * 12 + now.month - anchor.month)
    while months > 0 and _add_months(anchor, months) > now:
        months -= 1
    while _add_months(anchor, months + 1) <= now:
        months += 1
    return Cycle(_add_months(anchor, months), _add_months(anchor, months + 1))


def _fits(plan: Plan, metric: str, needed: int) -> bool:
    if metric not in plan.limits:
        return False
    limit = plan.limits[metric]
    return limit is None or limit >= needed


def _level(value: FeatureValue) -> int:
    return _LEVELS.get(value, 0)


@dataclass(frozen=True)
class Entitlements:
    user_id: UUID
    plan: Plan
    source: Source
    limits: Mapping[str, int | None]
    features: Mapping[str, FeatureValue]
    catalog: tuple[Plan, ...]  # Every plan, by rank.
    cycle: Cycle
    now: datetime
    trial_ends_at: datetime | None = None
    paid_until: datetime | None = None  # End of the trial or the paid period, if any.

    @property
    def engines(self) -> tuple[str, ...]:
        return self.plan.engines

    # Features ----------------------------------------------------------------------------------

    def allows(self, feature: str, need: str = FULL) -> bool:
        """KeyError for a feature that no plan knows: a mistake in the code, not a refusal."""
        return _level(self.features[feature]) >= _NEEDED[need]

    def require(self, feature: str, need: str = FULL) -> None:
        if self.allows(feature, need):
            return
        # Only a higher plan: an override may have taken a feature away from this one.
        plan = next(
            (
                p
                for p in self.catalog
                if p.rank > self.plan.rank
                and _level(p.features.get(feature, False)) >= _NEEDED[need]
            ),
            None,
        )
        if plan is None:
            raise problem(403, "not_available", "This is not available on your account.")
        raise problem(
            402,
            "plan_required",
            f"This starts on the {plan.name} plan.",
            required_plan=plan.id,
        )

    # Limits ------------------------------------------------------------------------------------

    def limit(self, metric: str) -> int | None:
        """None means no limit. KeyError for a limit that no plan knows."""
        return self.limits[metric]

    def require_room(
        self, metric: str, used: int, amount: int = 1, *, code: str = "limit_reached"
    ) -> None:
        """Refuses when `used + amount` would pass the limit. Call it under the account's lock
        (private.lock_account) when `used` is counted from rows, so two requests cannot pass the
        limit together."""
        limit = self.limit(metric)
        if limit is None or used + amount <= limit:
            return
        needed = used + amount
        bigger = next(
            (p for p in self.catalog if p.rank > self.plan.rank and _fits(p, metric, needed)), None
        )
        noun = "brand" if (metric, limit) == ("brands", 1) else _NOUNS.get(metric, metric)
        message = (
            f"Your plan includes {limit} {noun}."
            if limit
            else f"Your plan does not include {noun}."
        )
        if bigger is None and metric in _ADD_ONS and self.plan.rank > 0:
            # BR-53: a paid plan can buy more of this, so it is a payment, not a wait.
            add_on, offer = _ADD_ONS[metric]
            raise problem(402, code, f"{message} {offer}", required_add_on=add_on)
        if bigger is None:
            raise problem(429, code, message + " No plan includes more.")
        raise problem(402, code, message, required_plan=bigger.id)

    def period_start(self, metric: str) -> date:
        if metric.endswith("_day"):
            return self.now.astimezone(UTC).date()
        if metric.endswith("_week"):
            today = self.now.astimezone(UTC).date()
            return today - timedelta(days=today.weekday())
        if metric.endswith("_month"):
            return self.cycle.start.astimezone(UTC).date()
        raise ValueError(f"{metric} has no period; count it from its rows instead")

    def use(
        self,
        connection: psycopg.Connection[Any],
        metric: str,
        *,
        key: str,
        amount: int = 1,
        scope: str = "",
        code: str = "limit_reached",
    ) -> None:
        """Counts one action against a limit with a period (BR-44, FR-10.3). A retry with the same
        key counts once. Call it in the transaction that starts the action, and release it with
        private.release_allowance if the action fails. A refusal carries `code`, as
        `require_room` does."""
        if connection.info.transaction_status != TransactionStatus.INTRANS:
            raise RuntimeError("count usage in the transaction that starts the action")
        start = self.period_start(metric)
        limit = self.limit(metric)
        row = connection.execute(
            "select private.use_allowance(%s, %s, %s, %s, %s, %s, %s)",
            (self.user_id, metric, scope, start, amount, limit, key),
        ).fetchone()
        if row and row[0]:
            return
        used = connection.execute(
            "select coalesce(sum(amount), 0)::int from usage_events where user_id = %s "
            "and metric = %s and scope = %s and period_start = %s and released_at is null",
            (self.user_id, metric, scope, start),
        ).fetchone()
        # use_allowance said no under the account's lock. The count is only for the message: a
        # release that committed since then must not turn the refusal into an error.
        counted = used[0] if used else 0
        self.require_room(metric, max(counted, limit or 0), amount, code=code)
        raise RuntimeError("use_allowance refused an action without a limit")


_ACCOUNT = """
select p.created_at,
  (select to_jsonb(s) from subscriptions s where s.user_id = p.id and s.status <> 'ended'),
  (select coalesce(sum(o.quantity * a.quantity), 0)::int from subscription_add_ons o
     join add_ons a on a.id = o.add_on_id
     where o.user_id = p.id and a.grants = 'questions' and o.status <> 'ended'
       and o.current_period_end + %(grace)s > %(now)s),
  (select coalesce(jsonb_object_agg(o.key, o.value), '{}') from entitlement_overrides o
     where o.user_id = p.id and o.expires_at > %(now)s)
from profiles p where p.id = %(user)s
"""


_PLANS = "select id, name, rank, engines, limits, features from plans order by rank"


def _catalog(rows: list[tuple[Any, ...]]) -> tuple[Plan, ...]:
    return tuple(
        Plan(id, name, rank, tuple(engines), dict(limits), dict(features))
        for id, name, rank, engines, limits, features in rows
    )


def _when(value: Any) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


def _plan_in_force(
    subscription: dict[str, Any] | None, now: datetime
) -> tuple[str, Source, datetime | None]:
    """Which plan the subscription gives now, even if a job or webhook has not run yet."""
    if subscription is None:
        return FREE, "free", None
    status = subscription["status"]
    period_end = _when(subscription["current_period_end"])
    trial_end = _when(subscription.get("trial_end"))
    if status == "trialing":
        # The trial counts as its plan, Starter, until it ends (Algorithm 14, BR-48).
        if trial_end and now < trial_end:
            return subscription["plan_id"], "trial", trial_end
        return FREE, "free", None
    if subscription["cancel_at_period_end"] and period_end and now >= period_end:
        return FREE, "free", None  # BR-52: access to the end of the paid period.
    if status == "active":
        # The payment provider renews the period and its webhook moves it on. A period that was
        # not renewed (a lost webhook, a wallet payment that does not renew) gets the same grace
        # as a failed payment, then ends.
        if period_end is None or now < period_end:
            return subscription["plan_id"], "subscription", None
        if now < period_end + GRACE:
            log.warning("subscription_not_renewed", subscription_id=subscription["id"])
            return subscription["plan_id"], "grace", None
        log.warning("subscription_expired_without_webhook", subscription_id=subscription["id"])
        return FREE, "free", None
    if status == "past_due":
        since = _when(subscription["past_due_since"])
        if since and now < since + GRACE:
            return subscription["plan_id"], "grace", None
    return FREE, "free", None


def _apply_overrides(
    plan: Plan, overrides: Mapping[str, Any], user: UUID, plan_limits: list[Mapping[str, Any]]
) -> tuple[dict[str, int | None], dict[str, FeatureValue]]:
    limits = dict(plan.limits)
    features = dict(plan.features)
    for key, value in overrides.items():
        # No limit (null) only where some plan has none: the code that uses the others needs a
        # number, for example the page limit of a crawl.
        unlimited = any(p.get(key, 0) is None for p in plan_limits)
        if key in limits and ((value is None and unlimited) or (type(value) is int and value >= 0)):
            limits[key] = value
        elif key in features and value in _LEVELS and type(value) in (bool, str):
            features[key] = value
        else:
            # Never a guess: an override that makes no sense changes nothing.
            log.warning("entitlement_override_ignored", user_id=str(user), key=key)
    return limits, features


def load(
    connection: psycopg.Connection[Any], user_id: UUID, *, now: datetime | None = None
) -> Entitlements:
    """Reads with the server's rights. A customer's rights would hide overrides (D-023)."""
    now = now or datetime.now(UTC)
    refused = "entitlements are read with the server's rights"
    try:
        with connection.pipeline():  # One round trip.
            asked_role = connection.execute("select current_user")
            asked_account = connection.execute(
                _ACCOUNT, {"user": user_id, "now": now, "grace": GRACE}
            )
            asked_plans = connection.execute(_PLANS)
    except psycopg.errors.InsufficientPrivilege:
        raise RuntimeError(refused) from None
    role = asked_role.fetchone()
    # Checked before the answers are used: a customer's rights would hide overrides.
    if role is None or role[0] == "kyro_user":
        raise RuntimeError(refused)
    row = asked_account.fetchone()
    plans = asked_plans.fetchall()
    if row is None:
        raise LookupError("no such account")
    created_at, subscription, extra_questions, overrides = row
    catalog = _catalog(plans)
    plan_id, source, trial_end = _plan_in_force(subscription, now)
    plan = next(p for p in catalog if p.id == plan_id)
    limits, features = _apply_overrides(plan, overrides, user_id, [p.limits for p in catalog])
    # Add-ons are for paid plans only (FR-10.16), and add to the plan's limit.
    if plan.rank > 0 and extra_questions and limits.get("questions") is not None:
        limits["questions"] = (limits["questions"] or 0) + extra_questions
    anchor = (
        _when(subscription["current_period_start"])
        if subscription and source != "free"
        else created_at
    )
    paid_until = None
    if subscription and source != "free":
        paid_until = trial_end if source == "trial" else _when(subscription["current_period_end"])
    return Entitlements(
        paid_until=paid_until,
        user_id=user_id,
        plan=plan,
        source=source,
        limits=limits,
        features=features,
        catalog=catalog,
        cycle=month_cycle(anchor or created_at, now),
        now=now,
        trial_ends_at=trial_end,
    )


def current_entitlements(user: CurrentUser, connection: Database) -> Entitlements:
    return load(connection, user)


Rights = Annotated[Entitlements, Depends(current_entitlements)]
