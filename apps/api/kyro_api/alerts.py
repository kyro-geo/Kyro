"""Alert emails beyond the weekly email (FR-2.5, BR-10, FR-10.18, D-098).

- A real score change: an engine's Measured Score for an ended week whose 95% band does not
  overlap the week before. Changes inside the band are noise and send nothing (BR-10).
- Usage near the limit: 80% of a monthly allowance used (credits, spot-checks, Off-Site drafts).

Each is queued once (a unique key) and composed from the stored records at send time, so an alert
whose facts changed or whose switch went off is not sent.
"""

from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

import psycopg
import structlog

from kyro_api import mail
from kyro_api.entitlements import load
from kyro_api.measure.stats import Band, overlaps

log = structlog.stdlib.get_logger(__name__)
Connection = psycopg.Connection[Any]

SCORE_KIND = "score_change"
USAGE_KIND = "usage_limit"
NEAR = 0.8  # The share of a monthly allowance that triggers the usage alert.
LOOK_BACK = timedelta(days=21)  # Weeks this recent are checked; older ones were checked already.


def _zone(name: str | None) -> ZoneInfo:
    try:
        return ZoneInfo(name or "UTC")
    except (ValueError, KeyError):
        return ZoneInfo("UTC")


def switch_on(connection: Connection, user: UUID, switch: str) -> bool:
    row = connection.execute(
        f"select {switch}, undeliverable from notification_preferences where user_id = %s",  # noqa: S608 - names from mail.ALERTS
        (user,),
    ).fetchone()
    return row is None or (row[0] is not False and row[1] is None)


# Score changes ----------------------------------------------------------------------------------

_MOVES = """
select s.engine, e.name, s.measured::float, s.ci_low::float, s.ci_high::float, s.model_id,
  p.measured::float, p.ci_low::float, p.ci_high::float, p.model_id
from scores s
join scores p on p.brand_id = s.brand_id and p.engine = s.engine and p.week = s.week - 7
join engines e on e.id = s.engine
where s.brand_id = %s and s.week = %s and s.measured is not null and p.measured is not null
order by s.engine
"""


def _moves(
    connection: Connection, brand: UUID, week: date, engines: Sequence[str]
) -> list[tuple[Any, ...]]:
    rows = connection.execute(_MOVES, (brand, week)).fetchall()
    return [
        r for r in rows
        if r[0] in engines and not overlaps(Band(r[6], r[7], r[8]), Band(r[2], r[3], r[4]))
    ]  # fmt: skip


def queue_score_alerts(connection: Connection, *, now: datetime | None = None) -> int:
    """Hourly. One email per brand and ended week with any engine outside its band."""
    now = now or datetime.now(UTC)
    rows = connection.execute(
        """
        select distinct s.brand_id, b.user_id, pr.timezone, s.week
        from scores s join brands b on b.id = s.brand_id and b.status = 'active'
        join profiles pr on pr.id = b.user_id
        join scores p on p.brand_id = s.brand_id and p.engine = s.engine and p.week = s.week - 7
        where s.engine is not null and s.measured is not null and p.measured is not null
          and s.week >= %s and (s.ci_low > p.ci_high or s.ci_high < p.ci_low)
        """,
        ((now - LOOK_BACK).date(),),
    ).fetchall()
    queued = 0
    for brand, user, zone, week in rows:
        if now.astimezone(_zone(zone)).date() < week + timedelta(days=7):
            continue  # The week has not ended where the customer lives: it can still move.
        if not switch_on(connection, user, "alert_real_change"):
            continue
        if not _moves(connection, brand, week, load(connection, user).engines):
            continue
        mail.queue(connection, user, SCORE_KIND, f"{brand}:{week.isoformat()}")
        queued += 1
    return queued


def compose_score(
    connection: Connection, user: UUID, key: str, site: str
) -> tuple[str, list[str]] | None:
    brand_text, _, week_text = key.partition(":")
    found = connection.execute(
        "select id, name, domain from brands where id::text = %s and user_id = %s "
        "and status = 'active'",
        (brand_text, user),
    ).fetchone()
    if found is None or not switch_on(connection, user, "alert_real_change"):
        return None
    brand, name, domain = found
    week = date.fromisoformat(week_text)
    moves = _moves(connection, brand, week, load(connection, user).engines)
    if not moves:
        return None
    title = name or domain
    lines = [f"Measured Scores for {title} moved beyond their noise band in the week of "
             f"{week.strftime('%d %B %Y').lstrip('0')}:", ""]  # fmt: skip
    model_changed = False
    for _, engine, now_v, low, high, model, before, b_low, b_high, b_model in moves:
        word = "up" if now_v > before else "down"
        lines.append(
            f"- {engine}: {word} from {before:.0f} (band {b_low:.0f}-{b_high:.0f}) to {now_v:.0f} "
            f"(band {low:.0f}-{high:.0f})"
        )
        if model and b_model and model != b_model:
            model_changed = True
            lines.append(f"  The engine's model changed this week ({b_model} to {model}).")
    lines += [
        "",
        "The bands do not overlap, so this is unlikely to be noise. It is an observation, not a "
        "cause: answers can change when the engine, your site or other sites change.",
    ]
    if model_changed:
        lines.append("A model change alone can move answers.")
    lines += ["", f"See the answers: {site}/queries"]
    return f"Your AI visibility changed: {title}", lines


# Usage near the limit ---------------------------------------------------------------------------

METERS = {
    "credits": "monthly credits",
    "spot_checks": "spot-checks",
    "offsite_drafts": "Off-Site drafts",
}


def _near(connection: Connection, user: UUID) -> tuple[Any, dict[str, tuple[int, int]]]:
    """The cycle, and each monthly allowance at or above 80% use: (used, limit)."""
    from kyro_api.account import get_usage  # Here: account imports the modules that import this.

    rights = load(connection, user)
    usage = get_usage(rights, connection)
    found: dict[str, tuple[int, int]] = {}
    monthly = usage.credits.monthly
    if monthly > 0:
        used = monthly - usage.credits.monthly_left
        if used >= NEAR * monthly:
            found["credits"] = (used, monthly)
    for meter in ("spot_checks", "offsite_drafts"):
        value = getattr(usage, meter)
        if value.limit and value.used >= NEAR * value.limit:
            found[meter] = (value.used, value.limit)
    return usage, found


def queue_usage_alerts(connection: Connection) -> int:
    """Hourly. Once per allowance and monthly cycle, on paid plans with the switch on."""
    users = connection.execute(
        "select distinct user_id from subscriptions "
        "where status in ('active', 'trialing', 'past_due')"
    ).fetchall()
    queued = 0
    for (user,) in users:
        if not switch_on(connection, user, "alert_usage_limit"):
            continue
        try:
            usage, near = _near(connection, user)
        except LookupError:
            continue
        for meter in near:
            start = usage.cycle_start.date().isoformat()
            mail.queue(connection, user, USAGE_KIND, f"{meter}:{start}")
            queued += 1
    return queued


def compose_usage(
    connection: Connection, user: UUID, key: str, site: str
) -> tuple[str, list[str]] | None:
    meter, _, start = key.partition(":")
    if meter not in METERS or not switch_on(connection, user, "alert_usage_limit"):
        return None
    usage, near = _near(connection, user)
    if usage.cycle_start.date().isoformat() != start or meter not in near:
        return None  # A new cycle began, or the allowance grew since it was queued.
    used, limit = near[meter]
    renews = usage.cycle_end.strftime("%d %B %Y").lstrip("0")
    noun = METERS[meter]
    lines = [
        f"You have used {used} of your {limit} {noun} this month. They renew on {renews}.",
        "",
        "Measuring never uses credits: your weekly scores keep coming either way.",
    ]
    if meter == "credits":
        lines.append(
            "If you need more before then, top-ups are in Plan & billing: "
            f"{site}/settings?tab=billing"
        )
    lines += ["", f"Usage: {site}/settings?tab=usage"]
    return f"You have used {used} of {limit} {noun}", lines
