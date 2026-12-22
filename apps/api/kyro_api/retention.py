"""History retention by plan (FR-10.20, BR-49, FT-120, D-078).

Daily. For each account whose plan in force keeps history for a limited time (`history_days` or
`history_months` in the plans configuration: 30 days on Free, 6 months on Starter), measurement
rows older than that are deleted. Only the measurement history is touched: answers, scores, Share
of Voice snapshots, spot-checks and the imported Google rows. The account, its brands, questions,
pages and drafts stay.

Deleting is off unless RETENTION_DELETE_ENABLED is true: until the team confirms (Q-018), the job
only counts what it would delete and logs it. It also clears the stored body of payment events that
failed more than 4 days ago (past Stripe's 3-day retry window), since it may hold personal data.
"""

import calendar
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import psycopg
import structlog
from psycopg import sql

from kyro_api import entitlements

log = structlog.stdlib.get_logger(__name__)
Connection = psycopg.Connection[Any]

# Table and the column that dates each row.
HISTORY = (
    ("probe_runs", "week"),
    ("scores", "week"),
    ("sov_snapshots", "week"),
    ("spot_checks", "created_at"),
    ("ga4_daily", "date"),
    ("gsc_daily", "date"),
    ("gsc_countries", "date"),
)
FAILED_EVENT_KEEP = timedelta(days=4)


@dataclass
class Swept:
    accounts: int = 0
    rows: dict[str, int] = field(default_factory=dict)
    failed: int = 0
    payloads_cleared: int = 0


def _cutoff(now: datetime, days: int | None, months: int | None) -> datetime | None:
    """The oldest moment kept: `history_days`, or `history_months` calendar months back."""
    if days is not None:
        return now - timedelta(days=days)
    if months is None:
        return None
    year, month = divmod(now.year * 12 + now.month - 1 - months, 12)
    day = min(now.day, calendar.monthrange(year, month + 1)[1])
    return now.replace(year=year, month=month + 1, day=day)


def _users(connection: Connection) -> list[UUID]:
    return [row[0] for row in connection.execute("select id from profiles order by id").fetchall()]


def run(connection: Connection, *, delete: bool, now: datetime | None = None) -> Swept:
    if not connection.autocommit:
        raise RuntimeError("retention needs an autocommit connection")
    now = now or datetime.now(UTC)
    swept = Swept()
    for user in _users(connection):
        try:
            rights = entitlements.load(connection, user, now=now)
        except Exception:  # One account never stops the others.
            swept.failed += 1
            log.exception("retention_plan_unreadable")
            continue
        cutoff = _cutoff(now, rights.limit("history_days"), rights.limit("history_months"))
        if cutoff is None:
            continue  # Kept in full.
        swept.accounts += 1
        try:
            with connection.transaction():
                for table, column in HISTORY:
                    where = sql.SQL(
                        "brand_id in (select id from brands where user_id = %s) and {} < %s"
                    ).format(sql.Identifier(column))
                    verb = sql.SQL("delete from {} where ") if delete else sql.SQL(
                        "select count(*) from {} where "
                    )  # fmt: skip
                    query = verb.format(sql.Identifier(table)) + where
                    # A week row goes only once its whole week (Monday to Sunday) is past.
                    before = cutoff - timedelta(days=6) if column == "week" else cutoff
                    cursor = connection.execute(query, (user, before))
                    count = cursor.rowcount if delete else int(cursor.fetchone()[0])  # type: ignore[index]
                    swept.rows[table] = swept.rows.get(table, 0) + count
        except psycopg.Error:
            swept.failed += 1  # Retried tomorrow; the other accounts go on.
            log.exception("retention_failed")
    swept.payloads_cleared = connection.execute(
        "update webhook_events set payload = null where status = 'failed' and payload is not null "
        "and received_at < %s",
        (now - FAILED_EVENT_KEEP,),
    ).rowcount
    log.info("retention_done", deleting=delete, accounts=swept.accounts, rows=swept.rows,
             failed=swept.failed, payloads_cleared=swept.payloads_cleared)  # fmt: skip
    return swept
