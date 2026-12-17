"""What the account may do, and the plans it can choose (FR-10.2, FR-10.14, BR-46).

The web app reads these to draw lock states. The API enforces the same decisions on every action, so
changing anything in the browser changes nothing (FT-107, FT-114).
"""

from datetime import datetime
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel

from kyro_api.db import Database
from kyro_api.entitlements import FeatureValue, Rights, Source
from kyro_api.errors import responses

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


class Catalog(BaseModel):
    plans: list[PlanInfo]
    add_ons: list[AddOn]
    credit_costs: dict[str, int]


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
def list_plans(connection: Database) -> Catalog:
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
