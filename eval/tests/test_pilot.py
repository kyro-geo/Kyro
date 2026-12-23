"""Evaluations 10 and 12, checked by hand, and "Not run" without enough rows."""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from pilot import Account, Call, FirstValue, cost_report, payment_fee_usd, quantile, ttfv_report

START = date(2027, 1, 4)


def call(account: str | None, cost: str, day: int, status: str = "succeeded") -> Call:
    return Call.model_validate(
        {
            "account": account,
            "provider": "openai",
            "model_id": "gpt-6-luna",
            "purpose": "probe",
            "status": status,
            "cost_usd": cost,
            "day": START + timedelta(days=day),
        }
    )


ACCOUNTS = [
    Account(account="a", plan="starter", currency="USD", period="month", price_minor=1900),
    Account(account="b", plan="pro", currency="USD", period="month", price_minor=4900),
    Account(account="c", plan="free"),
]


def test_fees_by_hand() -> None:
    # Stripe: 19 * 5.6% + 0.30 = 1.364. Safepay: 2.5%.
    assert payment_fee_usd(Decimal(19), "USD") == Decimal("1.364")
    assert payment_fee_usd(Decimal(20), "PKR") == Decimal("0.5")
    assert payment_fee_usd(Decimal(0), "USD") == 0


def test_cost_report_by_hand() -> None:
    # Seven days. Starter spends $1.40 (scaled to 30 days: $6.00), Pro $2.10 ($9.00).
    calls = [call("a", "0.70", 0), call("a", "0.70", 6), call("b", "2.10", 3)]
    calls.append(call("a", "5.00", 2, status="running"))  # Unsettled: left out and counted.
    title, lines = cost_report(ACCOUNTS, calls)
    text = "\n".join(lines)
    assert title.startswith("Evaluation 10")
    assert "7 days" in text
    assert "1 calls are still marked running" in text
    # Starter: 1 - (6.00 + 1.364) / 19 = 61%, under the 65% typical target.
    assert "| starter | 1 | $6.00 | $6.00 | $5.20 / $6.67 | 61% | 61% | no |" in text
    # Pro: fee 49 * 5.6% + 0.30 = 3.044; 1 - (9.00 + 3.044) / 49 = 75%.
    assert "| pro | 1 | $9.00 | $9.00 | $15.42 / $19.97 | 75% | 75% | yes |" in text
    assert "| free | 0 | $0.00 | $0.00 |  | no price | no price | |" in text
    assert "| agency | 0 | not measured |" in text
    assert "| probe | openai | `gpt-6-luna` | 3 | 0 | $3.50 | $1.1667 |" in text


def test_cost_report_needs_a_weekly_cycle() -> None:
    _, lines = cost_report(ACCOUNTS, [call("a", "1", 0), call("a", "1", 5)])
    assert lines[0].startswith("**Not run.**")
    assert "2 settled rows over 6 days" in lines[0]
    _, lines = cost_report(ACCOUNTS, [])
    assert "0 settled rows over 0 days" in lines[0]


def test_yearly_and_pkr_prices_become_monthly_usd() -> None:
    pkr = Account(account="d", plan="pro", currency="PKR", period="month", price_minor=999900)
    yearly = Account(account="e", plan="pro", currency="USD", period="year", price_minor=49000)
    calls = [call("d", "0", 0), call("d", "0", 6)]
    # Rs 9,999 / 280 = $35.71; fee 2.5%: margin 1 - 0.025 = 98% with no AI cost.
    assert "| pro | 1 | $0.00 | $0.00 | $15.42 / $19.97 | 98% | 98% | yes |" in "\n".join(
        cost_report([pkr], calls)[1]
    )
    # $490 / 12 = $40.83; fee 40.83 * 5.6% + 0.30 = 2.587: 94%.
    assert "| 94% | 94% |" in "\n".join(cost_report([yearly], calls)[1])


T0 = datetime(2027, 1, 4, 9, tzinfo=UTC)
NOW = T0 + timedelta(days=1)


def brand(name: str, minutes: float | None, *, entered: datetime = T0) -> FirstValue:
    snapshot = None if minutes is None else entered + timedelta(minutes=minutes)
    return FirstValue(
        brand=name,
        url_at=entered,
        readiness_at=entered + timedelta(minutes=1),
        snapshot_at=snapshot,
        observed_until=NOW,
    )


def test_ttfv_by_hand() -> None:
    rows = [brand(str(m), m) for m in (2, 3, 4, 5, 6, 7, 8, 9, 12)]
    rows.append(brand("never", None))
    rows.append(brand("new", None, entered=NOW - timedelta(minutes=20)))  # Still setting up.
    title, lines = ttfv_report(rows)
    text = "\n".join(lines)
    assert title.startswith("Evaluation 12")
    assert "Brands: 10; without a snapshot: 1" in text
    # Nearest rank: p50 is the 5th of 10 (6 min), p90 the 9th (12 min).
    assert "| First measured snapshot | 6.0 min | 12.0 min |" in text
    assert "| Readiness score | 1.0 min | 1.0 min |" in text
    assert "Within 10 minutes: 8 of 10." in text


def test_ttfv_says_not_reached_when_the_quantile_has_no_snapshot() -> None:
    rows = [brand(str(m), m) for m in (2, 3, 4, 5, 6, 7, 8, 9)]
    rows += [brand(f"x{i}", None) for i in "ab"]
    assert "| First measured snapshot | 6.0 min | not reached |" in "\n".join(ttfv_report(rows)[1])


def test_ttfv_needs_ten_brands() -> None:
    _, lines = ttfv_report([brand("a", 3)])
    assert lines[0].startswith("**Not run.**") and "1 so far" in lines[0]


def test_quantile_is_an_observed_value() -> None:
    assert quantile([1, 2, 3, 4], 0.5) == 2
    assert quantile([5], 0.9) == 5


def test_rows_from_the_export_parse() -> None:
    row = '{"brand": "h", "url_at": "2027-01-04 09:00:00+00:00", "readiness_at": null, '
    row += '"snapshot_at": null, "observed_until": "2027-01-05 09:00:00+00:00"}'
    assert FirstValue.model_validate_json(row).snapshot_at is None
    line = '{"account": null, "provider": "p", "model_id": "m", "purpose": "probe", '
    line += '"status": "failed", "cost_usd": "0.010000", "day": "2027-01-04"}'
    assert Call.model_validate_json(line).cost_usd == Decimal("0.01")
