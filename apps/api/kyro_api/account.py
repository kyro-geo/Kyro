"""What the account may do, and the plans it can choose (FR-10.2, FR-10.14, BR-46).

The web app reads these to draw lock states. The API enforces the same decisions on every action, so
changing anything in the browser changes nothing (FT-107, FT-114).
"""

from datetime import UTC, date, datetime
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from kyro_api.credits import ensure_monthly_credits
from kyro_api.db import Database, ask
from kyro_api.entitlements import FeatureValue, Rights, Source
from kyro_api.errors import responses
from kyro_api.measure.run import week_of
from kyro_api.settings import Settings, get_settings

router = APIRouter(prefix="/api", tags=["account"])


class Price(BaseModel):
    currency: str
    period: str
    amount_minor: int  # Cents or paisa.


class PlanInfo(BaseModel):
    id: str
    name: str
    rank: int
    on_sale: bool
    trial_days: int
    engines: list[str]
    limits: dict[str, int | None]
    features: dict[str, FeatureValue]
    prices: list[Price]


class AddOn(BaseModel):
    id: str
    name: str
    grants: str
    quantity: int
    valid_months: int | None
    prices: list[Price]


SettingsDep = Annotated[Settings, Depends(get_settings)]


class Catalog(BaseModel):
    plans: list[PlanInfo]
    add_ons: list[AddOn]
    credit_costs: dict[str, int]
    test_mode: bool  # True until billing live mode: the pricing page says no payment is taken.


class PlanRef(BaseModel):
    id: str
    name: str


class AccountRights(BaseModel):
    plan: PlanRef
    source: Source
    trial_ends_at: datetime | None
    cycle_start: datetime
    cycle_end: datetime
    engines: list[str]
    limits: dict[str, int | None]
    features: dict[str, FeatureValue]


def _prices(connection: Database, column: str) -> dict[str, list[Price]]:
    found: dict[str, list[Price]] = {}
    rows = connection.execute(
        f"select {column}, currency, period, amount_minor from prices "  # noqa: S608 - fixed name
        f"where {column} is not null order by currency, period"
    ).fetchall()
    for owner, currency, period, amount in rows:
        found.setdefault(owner, []).append(
            Price(currency=currency, period=period, amount_minor=amount)
        )
    return found


@router.get("/plans", operation_id="listPlans")
def list_plans(connection: Database, settings: SettingsDep) -> Catalog:
    """Public: the pricing page and the Plan & billing tab read the same configuration."""
    plan_prices = _prices(connection, "plan_id")
    add_on_prices = _prices(connection, "add_on_id")
    plans: list[Any] = connection.execute(
        "select id, name, rank, on_sale, trial_days, engines, limits, features from plans "
        "order by rank"
    ).fetchall()
    add_ons: list[Any] = connection.execute(
        "select id, name, grants, quantity, valid_months from add_ons order by id"
    ).fetchall()
    costs = connection.execute("select action, credits from credit_costs order by action")
    return Catalog(
        plans=[
            PlanInfo(
                id=id,
                name=name,
                rank=rank,
                on_sale=on_sale,
                trial_days=trial_days,
                engines=engines,
                limits=limits,
                features=features,
                prices=plan_prices.get(id, []),
            )
            for id, name, rank, on_sale, trial_days, engines, limits, features in plans
        ],
        add_ons=[
            AddOn(
                id=id,
                name=name,
                grants=grants,
                quantity=quantity,
                valid_months=valid_months,
                prices=add_on_prices.get(id, []),
            )
            for id, name, grants, quantity, valid_months in add_ons
        ],
        credit_costs=dict(costs.fetchall()),
        test_mode=not settings.billing_live_mode,
    )


@router.get("/account/entitlements", operation_id="getEntitlements", responses=responses(401, 403))
def get_entitlements(rights: Rights) -> AccountRights:
    return AccountRights(
        plan=PlanRef(id=rights.plan.id, name=rights.plan.name),
        source=rights.source,
        trial_ends_at=rights.trial_ends_at,
        cycle_start=rights.cycle.start,
        cycle_end=rights.cycle.end,
        engines=list(rights.engines),
        limits=dict(rights.limits),
        features=dict(rights.features),
    )


class CreditGrant(BaseModel):
    kind: str
    credits: int
    left: int
    expires_at: datetime


class CreditUsage(BaseModel):
    monthly: int  # Granted for this cycle.
    monthly_left: int
    extra: list[CreditGrant]  # Top-ups and adjustments that can still be spent.
    held: int  # Reserved by generations that have not finished.
    charged: int  # Charged in this cycle, after refunds.
    left: int


class Meter(BaseModel):
    used: int
    limit: int | None  # None: no limit.


class Activity(BaseModel):
    action: str
    quantity: int
    credits: int
    state: str
    at: datetime


class EngineAnswers(BaseModel):
    engine: str
    name: str
    answers: int


class Usage(BaseModel):
    cycle_start: datetime
    cycle_end: datetime
    credits: CreditUsage
    questions: Meter
    brands: Meter
    spot_checks: Meter
    offsite_drafts: Meter
    scans_today: Meter
    competitors: Meter  # All brands together.
    pages_per_scan: int | None
    # Answers stored this week for each engine: weekly runs, re-runs and spot-checks (D-121).
    week: date
    engine_answers: list[EngineAnswers]
    recent: list[Activity]


_USAGE = """
select
  coalesce(sum(credits) filter (where kind = 'monthly' and valid_from = %(start)s
    and revoked_at is null), 0)::int,
  coalesce(sum(remaining) filter (where kind = 'monthly' and live), 0)::int,
  coalesce(sum(remaining) filter (where live), 0)::int,
  (select coalesce(sum(credits), 0)::int from credit_reservations
     where user_id = %(user)s and state = 'reserved'),
  (select coalesce(sum(charged_credits), 0)::int from credit_reservations
     where user_id = %(user)s and state = 'charged' and settled_at >= %(start)s),
  (select count(*)::int from prompts p join brands b on b.id = p.brand_id
     where b.user_id = %(user)s and b.archived_at is null and p.status in ('suggested', 'active')),
  (select count(*)::int from brands where user_id = %(user)s and archived_at is null),
  (select coalesce(sum(amount), 0)::int from usage_events where user_id = %(user)s
     and metric = 'spot_checks_month' and period_start = %(start_day)s and released_at is null),
  (select coalesce(sum(amount), 0)::int from usage_events where user_id = %(user)s
     and metric = 'offsite_drafts_month' and period_start = %(start_day)s and released_at is null),
  (select coalesce(sum(amount), 0)::int from usage_events where user_id = %(user)s
     and metric = 'website_scan' and period_start = %(today)s and released_at is null)
from credit_grants g
cross join lateral (
  select g.valid_from <= now() and g.expires_at > now() and g.revoked_at is null as live
) l
where g.user_id = %(user)s
"""


def _week(connection: Database, user: UUID) -> date:
    row = connection.execute("select timezone from profiles where id = %s", (user,)).fetchone()
    return week_of(datetime.now(UTC), row[0] if row else "UTC")


@router.get("/account/usage", operation_id="getUsage", responses=responses(401, 403))
def get_usage(rights: Rights, connection: Database) -> Usage:
    """FR-10.3, FR-10.11: every number is a sum of ledger rows (FT-97, FT-108). Questions and
    credits are one pool for the account, so Agency shows pooled totals."""
    ensure_monthly_credits(connection, rights)
    user = rights.user_id
    values = {
        "user": user,
        "start": rights.cycle.start,
        "start_day": rights.period_start("spot_checks_month"),
        "today": rights.period_start("scans_per_brand_day"),
    }
    week = _week(connection, user)
    with connection.pipeline():  # One round trip.
        asked_usage = ask(connection, _USAGE, values)
        asked_extra = ask(
            connection,
            "select kind, credits, remaining, expires_at from credit_grants where user_id = %s "
            "and kind <> 'monthly' and remaining > 0 and revoked_at is null "
            "and valid_from <= now() and expires_at > now() order by expires_at",
            (user,),
        )
        asked_recent = ask(
            connection,
            "select action, quantity, coalesce(charged_credits, credits), state, created_at "
            "from credit_reservations where user_id = %s order by created_at desc limit 20",
            (user,),
        )
        asked_engines = ask(
            connection,
            "select e.id, e.name, count(*)::int from probe_runs r "
            "join engines e on e.id = r.engine "
            "join brands b on b.id = r.brand_id where b.user_id = %s and r.week = %s "
            "and r.status = 'succeeded' group by e.id, e.name order by e.name",
            (user, week),
        )
        asked_tracked = ask(
            connection,
            "select count(*)::int from competitors c join brands b on b.id = c.brand_id "
            "where b.user_id = %s and b.archived_at is null and c.status = 'active'",
            (user,),
        )
    row = asked_usage.fetchone()
    assert row is not None  # noqa: S101 - an aggregate always returns a row
    monthly, monthly_left, left, held, charged, questions, brands, spots, drafts, scans = row
    extra = asked_extra.fetchall()
    recent = asked_recent.fetchall()
    engines = asked_engines.fetchall()
    tracked = asked_tracked.fetchone()
    per_brand, brand_limit = rights.limit("competitors_per_brand"), rights.limit("brands")
    # The limit that brands.py enforces: for the account, so a changed address gives no new scans.
    daily_scans = (rights.limit("scans_per_brand_day") or 0) * (rights.limit("brands") or 0)
    return Usage(
        cycle_start=rights.cycle.start,
        cycle_end=rights.cycle.end,
        credits=CreditUsage(
            monthly=monthly,
            monthly_left=monthly_left,
            extra=[
                CreditGrant(kind=kind, credits=total, left=rest, expires_at=end)
                for kind, total, rest, end in extra
            ],
            held=held,
            charged=charged,
            left=left,
        ),
        questions=Meter(used=questions, limit=rights.limit("questions")),
        brands=Meter(used=brands, limit=rights.limit("brands")),
        spot_checks=Meter(used=spots, limit=rights.limit("spot_checks_month")),
        offsite_drafts=Meter(used=drafts, limit=rights.limit("offsite_drafts_month")),
        scans_today=Meter(used=scans, limit=daily_scans),
        competitors=Meter(
            used=tracked[0] if tracked else 0,
            limit=None if per_brand is None or brand_limit is None else per_brand * brand_limit,
        ),
        pages_per_scan=rights.limit("pages_per_scan"),
        week=week,
        engine_answers=[EngineAnswers(engine=i, name=n, answers=a) for i, n, a in engines],
        recent=[
            Activity(action=action, quantity=quantity, credits=amount, state=state, at=at)
            for action, quantity, amount, state, at in recent
        ],
    )
