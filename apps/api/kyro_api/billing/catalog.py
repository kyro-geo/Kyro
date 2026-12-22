"""Which Stripe Price stands for which plan, period or add-on (D-074).

The amounts live only in the `prices` table. STRIPE_PRICE_IDS names the Stripe Price that the team
created for each of them (docs/runbooks/billing-setup.md), with keys such as "starter:month",
"pro:year", "credits_10:once" and "questions_25:month".
"""

from dataclasses import dataclass

from kyro_api.settings import Settings

PLANS = ("starter", "pro", "agency")
PERIODS = ("month", "year")
TOP_UP = "credits_10"
EXTRA_QUESTIONS = "questions_25"
# Subscription metadata that carries a scheduled downgrade with the change itself (D-074): a plan
# id, or NOT_SCHEDULED. Read by the subscription handler from the event that Stripe sends. It stays
# on the subscription after use, so every plan change must set it: Kyro's routes do, and a change
# made anywhere else (the Customer Portal, if plan changes are ever enabled there) must too.
SCHEDULE_KEY = "kyro_scheduled_plan"
NOT_SCHEDULED = "none"


@dataclass(frozen=True)
class Item:
    kind: str  # "plan" or "add_on"
    id: str  # The plan or add-on ID in Kyro's tables.
    period: str  # "month", "year" or "once"


def price_id(settings: Settings, item_id: str, period: str) -> str | None:
    value = settings.stripe_price_ids.get(f"{item_id}:{period}")
    return value if value and value.startswith("price_") else None


def item_of(settings: Settings, stripe_price: str | None) -> Item | None:
    """What a Stripe Price is to Kyro, or None for a price Kyro does not sell."""
    if not stripe_price:
        return None
    for key, value in settings.stripe_price_ids.items():
        if value == stripe_price:
            item_id, _, period = key.partition(":")
            if item_id in PLANS and period in PERIODS:
                return Item("plan", item_id, period)
            if (item_id, period) in ((TOP_UP, "once"), (EXTRA_QUESTIONS, "month")):
                return Item("add_on", item_id, period)
    return None
