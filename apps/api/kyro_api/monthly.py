"""The monthly report email (FR-8.3, FR-10.18, D-122): once per brand and month, on Starter and
above. The report is a page behind sign-in that the browser saves as a PDF (D-097), so the email
links to it and attaches nothing. No score is in the email, and nothing is sent for a month
without a measurement."""

from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from uuid import UUID

import psycopg

from kyro_api import mail
from kyro_api.alerts import _zone, switch_on
from kyro_api.entitlements import load
from kyro_api.weekly import _plain

Connection = psycopg.Connection[Any]
KIND = "monthly_report"
FEATURE = "pdf_report"
OPENS = time(8)
WINDOW = timedelta(days=2)  # A worker that was down on the 1st still sends on the 2nd.


def due_month(now: datetime, zone: str | None) -> date | None:
    """The first day of the ended month, or None outside the first two days from 08:00 local."""
    local = now.astimezone(_zone(zone))
    first = local.date().replace(day=1)
    opens = datetime.combine(first, OPENS, local.tzinfo)
    if not opens <= local < opens + WINDOW:
        return None
    return (first - timedelta(days=1)).replace(day=1)


def _measured(connection: Connection, brand: UUID, month: date) -> bool:
    after = (month + timedelta(days=32)).replace(day=1)
    return (
        connection.execute(
            "select 1 from scores where brand_id = %s and engine is not null "
            "and measured is not null and week >= %s and week < %s limit 1",
            (brand, month, after),
        ).fetchone()
        is not None
    )


def _allowed(connection: Connection, user: UUID) -> bool:
    try:
        return load(connection, user).allows(FEATURE) and switch_on(connection, user, FEATURE)
    except LookupError:  # A deleted account.
        return False


def queue_monthly(connection: Connection, *, now: datetime | None = None) -> int:
    """Hourly. One email per active brand and ended month (a unique key)."""
    now = now or datetime.now(UTC)
    queued = 0
    for brand, user, zone in connection.execute(
        "select b.id, b.user_id, p.timezone from brands b join profiles p on p.id = b.user_id "
        "where b.status = 'active'"
    ).fetchall():
        month = due_month(now, zone)
        if month is None or not _allowed(connection, user):
            continue
        if not _measured(connection, brand, month):
            continue
        mail.queue(connection, user, KIND, f"{brand}:{month.isoformat()}")
        queued += 1
    return queued


def compose(
    connection: Connection, user: UUID, key: str, site: str
) -> tuple[str, list[str]] | None:
    """Subject and lines; None when the plan, the switch or the brand changed since."""
    brand_text, _, month_text = key.partition(":")
    found = connection.execute(
        "select id, name, domain from brands where id::text = %s and user_id = %s "
        "and status = 'active'",
        (brand_text, user),
    ).fetchone()
    if found is None or not _allowed(connection, user):
        return None
    month = date.fromisoformat(month_text)
    if not _measured(connection, found[0], month):
        return None  # The history was deleted since.
    name = _plain(found[1] or found[2])
    link = f"{site}/report?brand={found[0]}"
    lines = [
        f"Your report for {name} is ready, with {month:%B %Y} measured.",
        "",
        f"Open the report: {link}",
        "It shows your latest results. Choose “Save as PDF” to keep or share a copy.",
    ]
    if load(connection, user).allows("white_label"):
        lines += ["", f"Without Kyro's name: {link}&white_label=1"]
    return f"{name}: your monthly report", lines
