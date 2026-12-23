"""Evaluations 10 and 12 of CLAUDE.md, Section 9: cost per customer, and time to first value.

Both read rows that `eval/export_pilot.py` writes from the database into `eval/work/` (never
committed). Without enough rows each reports "Not run" and what it needs: no number is invented.
Nothing here calls a provider or a database.
"""

import math
from collections import defaultdict
from collections.abc import Sequence
from datetime import date, datetime, timedelta
from decimal import Decimal
from statistics import median
from typing import Literal

from pydantic import BaseModel, ConfigDict


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


# Evaluation 10: cost per task and per customer -------------------------------------------------


class Account(Strict):
    """One account's plan at the end of the window. `price_minor` is per billing period."""

    account: str  # A hash of the account's ID, never the ID or the email.
    plan: Literal["free", "trial", "starter", "pro", "agency"]
    currency: Literal["USD", "PKR"] | None = None
    period: Literal["month", "year"] | None = None
    price_minor: int | None = None


class Call(Strict):
    """One row of `llm_calls`. `account` is None for calls made for no account."""

    account: str | None
    provider: str
    model_id: str
    purpose: str
    status: Literal["running", "succeeded", "failed"]
    cost_usd: Decimal
    day: date


# CLAUDE.md Section 11: the planned USD cost per customer a month, at full and at typical use,
# including payment fees. These are estimates from vendor prices, the numbers to compare against.
MODEL: dict[str, tuple[Decimal, Decimal]] = {
    "starter": (Decimal("6.67"), Decimal("5.20")),
    "pro": (Decimal("19.97"), Decimal("15.42")),
    "agency": (Decimal("44.54"), Decimal("34.90")),
}
TARGET_FULL = Decimal("0.55")  # Lowest gross margin at full use (USD plans).
TARGET_TYPICAL = Decimal("0.65")  # Lowest gross margin at typical use (USD plans).
PKR_PER_USD = Decimal("280")  # CLAUDE.md Section 11's rate; replace with the day's rate.
MIN_DAYS = 7  # One full weekly cycle of probing.


def payment_fee_usd(price_usd: Decimal, currency: str) -> Decimal:
    """Stripe about 5.1% + $0.30 on international cards plus 0.5% for Stripe Tax; Safepay 2.5%."""
    if price_usd == 0:
        return Decimal(0)
    if currency == "PKR":
        return price_usd * Decimal("0.025")
    return price_usd * Decimal("0.056") + Decimal("0.30")


def monthly_price_usd(account: Account) -> Decimal | None:
    if account.price_minor is None or account.currency is None or account.period is None:
        return None
    price = Decimal(account.price_minor) / 100
    if account.period == "year":
        price /= 12
    return price / PKR_PER_USD if account.currency == "PKR" else price


def quantile(values: Sequence[float], q: float) -> float:
    """The nearest-rank quantile: an observed value, never an interpolated one."""
    ordered = sorted(values)
    return ordered[max(0, math.ceil(q * len(ordered)) - 1)]


def _usd(value: Decimal | float) -> str:
    return f"${Decimal(value):.2f}"


def _pct(value: Decimal) -> str:
    return f"{value * 100:.0f}%"


def cost_report(accounts: Sequence[Account], calls: Sequence[Call]) -> tuple[str, list[str]]:
    title = "Evaluation 10: cost per task and per customer"
    settled = [c for c in calls if c.status != "running"]
    days = {c.day for c in settled}
    if not settled or (max(days) - min(days)).days + 1 < MIN_DAYS:
        span = 0 if not settled else (max(days) - min(days)).days + 1
        return title, [
            f"**Not run.** It needs `llm_calls` rows over at least {MIN_DAYS} days (one weekly "
            f"cycle); {len(settled)} settled rows over {span} days so far."
        ]
    window = (max(days) - min(days)).days + 1
    scale = Decimal(30) / window
    lines = [
        f"Window: {min(days)} to {max(days)} ({window} days); costs are scaled to 30 days. "
        f"Settled calls: {len(settled)}; total {_usd(sum(c.cost_usd for c in settled))}.",
    ]
    running = len(calls) - len(settled)
    if running:
        lines.append(
            f"{running} calls are still marked running and are left out; each holds its highest "
            "possible cost until it settles."
        )
    by_account: dict[str, Decimal] = defaultdict(Decimal)
    for call in settled:
        by_account[call.account or "(no account)"] += call.cost_usd
    lines += [
        "",
        "## Per customer a month",
        "",
        "Margin is 1 minus (measured AI cost plus the estimated payment fee) over the price. It "
        "leaves out fixed costs (about $65 a month lean). The model columns are CLAUDE.md "
        "Section 11's estimates, which include fees.",
        "",
        "| Plan | Paying accounts | Median cost | Highest cost | Model typical / full | "
        "Margin at median | Margin at highest | Inside target |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for plan in ("free", "trial", "starter", "pro", "agency"):
        members = [a for a in accounts if a.plan == plan]
        costs = [by_account.get(a.account, Decimal(0)) * scale for a in members]
        if not members:
            lines.append(f"| {plan} | 0 | not measured | not measured | | | | |")
            continue
        typical, full = Decimal(median(costs)), max(costs)
        priced = [(a, p) for a in members if (p := monthly_price_usd(a))]
        model = MODEL.get(plan)
        model_text = f"{_usd(model[1])} / {_usd(model[0])}" if model else ""
        if not priced:
            lines.append(
                f"| {plan} | 0 | {_usd(typical)} | {_usd(full)} | {model_text} | no price | "
                "no price | |"
            )
            continue
        # One price per plan row: the most common currency and period among its accounts.
        account, price = max(priced, key=lambda ap: sum(1 for b, _ in priced if b == ap[0]))
        fee = payment_fee_usd(price, account.currency or "USD")
        at_typical = 1 - (typical + fee) / price
        at_full = 1 - (full + fee) / price
        inside = at_typical >= TARGET_TYPICAL and at_full >= TARGET_FULL
        lines.append(
            f"| {plan} | {len(priced)} | {_usd(typical)} | {_usd(full)} | {model_text} | "
            f"{_pct(at_typical)} | {_pct(at_full)} | {'yes' if inside else 'no'} |"
        )
    lines += [
        "",
        "Targets on USD plans: at least 65% at typical use and 55% at full use. The highest-cost "
        "account stands in for full use only when someone used the whole plan. With few accounts "
        "the median is not a stable estimate of typical use.",
        "",
        "## By purpose and model",
        "",
        "| Purpose | Provider | Model | Calls | Failed | Cost | Cost a call |",
        "|---|---|---|---|---|---|---|",
    ]
    groups: dict[tuple[str, str, str], list[Call]] = defaultdict(list)
    for call in settled:
        groups[(call.purpose, call.provider, call.model_id)].append(call)
    for (purpose, provider, model_id), rows in sorted(groups.items()):
        total = sum((c.cost_usd for c in rows), Decimal(0))
        failed = sum(c.status == "failed" for c in rows)
        lines.append(
            f"| {purpose} | {provider} | `{model_id}` | {len(rows)} | {failed} | {_usd(total)} | "
            f"${total / len(rows):.4f} |"
        )
    return title, lines


# Evaluation 12: time to first value -------------------------------------------------------------


class FirstValue(Strict):
    """One brand: when its URL was entered, and when its first measured snapshot was stored."""

    brand: str  # A hash of the brand's ID.
    url_at: datetime
    readiness_at: datetime | None
    snapshot_at: datetime | None
    observed_until: datetime  # When the rows were exported.


TARGET_MINUTES = 10
IN_PROGRESS = timedelta(hours=1)  # Younger brands without a snapshot are still being set up.
MIN_BRANDS = 10


def _minutes(start: datetime, end: datetime | None) -> float:
    return math.inf if end is None else (end - start).total_seconds() / 60


def _quantile_text(values: Sequence[float], q: float) -> str:
    value = quantile(values, q)
    return "not reached" if math.isinf(value) else f"{value:.1f} min"


def ttfv_report(rows: Sequence[FirstValue]) -> tuple[str, list[str]]:
    title = "Evaluation 12: time to first value"
    done = [
        r for r in rows if r.snapshot_at is not None or r.observed_until - r.url_at > IN_PROGRESS
    ]
    if len(done) < MIN_BRANDS:
        return title, [
            f"**Not run.** It needs at least {MIN_BRANDS} real sign-ups on the main database "
            f"that entered a URL more than an hour before the export, or reached a "
            f"snapshot; {len(done)} so far."
        ]
    snapshot = [_minutes(r.url_at, r.snapshot_at) for r in done]
    readiness = [_minutes(r.url_at, r.readiness_at) for r in done]
    within = sum(m <= TARGET_MINUTES for m in snapshot)
    missing = sum(math.isinf(m) for m in snapshot)
    return title, [
        f"Brands: {len(done)}; without a snapshot: {missing} (counted as not reached, so they "
        "push the quantiles up rather than being dropped).",
        "",
        "| From URL to | p50 | p90 |",
        "|---|---|---|",
        f"| Readiness score | {_quantile_text(readiness, 0.5)} | "
        f"{_quantile_text(readiness, 0.9)} |",
        f"| First measured snapshot | {_quantile_text(snapshot, 0.5)} | "
        f"{_quantile_text(snapshot, 0.9)} |",
        "",
        f"Within {TARGET_MINUTES} minutes: {within} of {len(done)}. The target is a Free snapshot "
        f"within {TARGET_MINUTES} minutes (CLAUDE.md Section 4).",
    ]
