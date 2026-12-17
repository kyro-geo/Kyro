"""The internal admin console (CLAUDE.md Section 8, D-038): the team watches the service here.

Only people in `admin_roles` can use it. Everyone else gets 404, so the console does not show that
it exists. Roles add up: a viewer reads, an operator also retries jobs, resolves alerts and turns
feature flags, and an owner also grants credits. Every change writes an `audit_log` row in the same
transaction as the change.

The admin tables have Row Level Security with no policy, so only the server's rights reach them;
this router reads with those rights after the role check. Personal data is shown to the team on
screen, but never written to logs or to the audit log.
"""

from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Annotated, Any, Literal
from uuid import UUID

import psycopg
import structlog
from fastapi import APIRouter, Depends, Path, Query
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from kyro_api import entitlements, jobs
from kyro_api.auth import CurrentUser
from kyro_api.db import Database
from kyro_api.errors import problem, responses
from kyro_api.logs import current_correlation_id
from kyro_api.settings import Settings, get_settings

log = structlog.stdlib.get_logger(__name__)
router = APIRouter(prefix="/api/admin", tags=["admin"], responses=responses(401, 404))

Role = Literal["viewer", "operator", "owner"]
RANK: dict[str, int] = {"viewer": 1, "operator": 2, "owner": 3}
CREDIT_VALIDITY = timedelta(days=365)  # As a top-up (CLAUDE.md Section 11).
MAX_ADJUSTMENT = 500  # A slip of the keyboard, not a limit on what the team may give.


class Admin(BaseModel):
    user_id: UUID
    role: Role


def _role_of(connection: psycopg.Connection[Any], user: UUID) -> Role | None:
    row = connection.execute("select role from admin_roles where user_id = %s", (user,)).fetchone()
    return row[0] if row else None


def needs(role: Role) -> Callable[..., Admin]:
    """A dependency: the caller holds `role` or a higher one, or the console does not exist."""

    def check(user: CurrentUser, connection: Database) -> Admin:
        held = _role_of(connection, user)
        if held is None or RANK[held] < RANK[role]:
            # 404 for a customer, and for a viewer who tries an operator's action.
            raise problem(404, "not_found", "Not found.")
        return Admin(user_id=user, role=held)

    return check


Viewer = Annotated[Admin, Depends(needs("viewer"))]
Operator = Annotated[Admin, Depends(needs("operator"))]
Owner = Annotated[Admin, Depends(needs("owner"))]


def _audit(
    connection: psycopg.Connection[Any],
    admin: Admin,
    action: str,
    target_type: str,
    target_id: str,
    detail: dict[str, Any],
) -> None:
    connection.execute(
        "insert into audit_log (actor_id, action, target_type, target_id, detail, correlation_id)"
        " values (%s, %s, %s, %s, %s, %s)",
        (admin.user_id, action, target_type, target_id, Jsonb(detail), current_correlation_id()),
    )
    log.info("admin_action", action=action, target_type=target_type)


# Who am I ------------------------------------------------------------------------------------


@router.get("/me")
def me(admin: Viewer) -> Admin:
    return admin


# Users, brands and plans ---------------------------------------------------------------------


class AdminUser(BaseModel):
    id: UUID
    email: str
    created_at: datetime
    confirmed: bool
    plan: str
    plan_source: str
    brands: int
    credits_left: int


class AdminUsers(BaseModel):
    total: int
    by_plan: dict[str, int]  # Of the users listed.
    users: list[AdminUser]


@router.get("/users")
def list_users(
    admin: Viewer,
    connection: Database,
    search: Annotated[str, Query(max_length=200)] = "",
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> AdminUsers:
    """The newest accounts, or those whose email contains `search`."""
    with connection.cursor(row_factory=dict_row) as cursor:
        total = cursor.execute("select count(*) as n from profiles").fetchone()
        rows = cursor.execute(
            """
            select p.id, u.email, p.created_at,
              -- The column differs between sign-in service versions, as in auth.py.
              coalesce(to_jsonb(u) ->> 'email_confirmed_at', to_jsonb(u) ->> 'confirmed_at')
                is not null as confirmed,
              (select count(*) from brands b where b.user_id = p.id) as brands,
              (select coalesce(sum(e.amount), 0) from credit_entries e
                 join credit_grants g on g.id = e.grant_id
                 where e.user_id = p.id and g.expires_at > now()) as credits_left
            from profiles p join auth.users u on u.id = p.id
            where %(search)s = '' or u.email ilike '%%' || %(search)s || '%%'
            order by p.created_at desc limit %(limit)s
            """,
            {"search": search.strip(), "limit": limit},
        ).fetchall()
    users = []
    for row in rows:
        rights = entitlements.load(connection, row["id"])
        users.append(AdminUser(**row, plan=rights.plan.id, plan_source=rights.source))
    by_plan: dict[str, int] = {}
    for user in users:
        by_plan[user.plan] = by_plan.get(user.plan, 0) + 1
    return AdminUsers(total=total["n"] if total else 0, by_plan=by_plan, users=users)


# Spend (BR-30) -------------------------------------------------------------------------------


class SpendDay(BaseModel):
    day: date
    provider: str
    calls: int
    failed: int
    cost_usd: Decimal


class SpendCustomer(BaseModel):
    user_id: UUID | None  # Null: calls for no single customer, such as the shared cache.
    email: str | None
    calls: int
    cost_usd: Decimal


class Spend(BaseModel):
    days: int
    by_day: list[SpendDay]
    by_customer: list[SpendCustomer]
    today_spent_usd: Decimal
    today_reserved_usd: Decimal
    cap_total_usd: Decimal
    cap_user_usd: Decimal


@router.get("/spend")
def spend(
    admin: Viewer,
    connection: Database,
    settings: Annotated[Settings, Depends(get_settings)],
    days: Annotated[int, Query(ge=1, le=90)] = 14,
) -> Spend:
    """From `llm_calls`, by the day whose counters hold the money (D-035)."""
    since = datetime.now(UTC).date() - timedelta(days=days - 1)
    with connection.cursor(row_factory=dict_row) as cursor:
        by_day = cursor.execute(
            """
            select coalesce(spend_day, created_at::date) as day, provider, count(*) as calls,
              count(*) filter (where status = 'failed') as failed, sum(cost_usd) as cost_usd
            from llm_calls where coalesce(spend_day, created_at::date) >= %s
            group by 1, 2 order by 1 desc, 2
            """,
            (since,),
        ).fetchall()
        by_customer = cursor.execute(
            """
            select c.user_id, u.email, count(*) as calls, sum(c.cost_usd) as cost_usd
            from llm_calls c left join auth.users u on u.id = c.user_id
            where coalesce(c.spend_day, c.created_at::date) >= %s
            group by 1, 2 order by 4 desc limit 20
            """,
            (since,),
        ).fetchall()
        today = cursor.execute(
            "select spent_usd, reserved_usd from spend_counters"
            " where day = (now() at time zone 'utc')::date and user_id is null"
        ).fetchone()
    return Spend(
        days=days,
        by_day=[SpendDay(**row) for row in by_day],
        by_customer=[SpendCustomer(**row) for row in by_customer],
        today_spent_usd=today["spent_usd"] if today else Decimal(0),
        today_reserved_usd=today["reserved_usd"] if today else Decimal(0),
        cap_total_usd=settings.spend_cap_total_usd,
        cap_user_usd=settings.spend_cap_user_usd,
    )


# Provider health -----------------------------------------------------------------------------


class ProviderHealth(BaseModel):
    provider: str
    calls: int  # Real calls in the last 24 hours; refusals by the guard are not calls.
    failed: int
    last_error: str | None
    last_success_at: datetime | None
    paused: bool  # The guard stopped calling it after repeated failures (D-035).


@router.get("/providers")
def providers(admin: Viewer, connection: Database) -> list[ProviderHealth]:
    with connection.cursor(row_factory=dict_row) as cursor:
        rows = cursor.execute(
            """
            with recent as (
              select provider, status, error_code, created_at from llm_calls
              where created_at > now() - interval '24 hours'
                and coalesce(error_code, '') not in
                  ('circuit_open', 'provider_paused', 'provider_rate_limit')
            ), names as (
              select distinct provider from llm_calls
              union select key from ops_alerts
              where kind = 'provider_paused' and resolved_at is null
            )
            select n.provider,
              (select count(*) from recent r where r.provider = n.provider) as calls,
              (select count(*) from recent r where r.provider = n.provider
                 and r.status = 'failed') as failed,
              (select r.error_code from recent r where r.provider = n.provider
                 and r.status = 'failed' order by r.created_at desc limit 1) as last_error,
              (select max(c.created_at) from llm_calls c where c.provider = n.provider
                 and c.status = 'succeeded') as last_success_at,
              exists (select from ops_alerts a where a.kind = 'provider_paused'
                 and a.key = n.provider and a.resolved_at is null) as paused
            from names n order by n.provider
            """
        ).fetchall()
    return [ProviderHealth(**row) for row in rows]


# Failed jobs ---------------------------------------------------------------------------------

JobKind = Literal["crawl", "probe"]


class FailedJob(BaseModel):
    kind: JobKind
    id: UUID
    brand_id: UUID
    domain: str
    error_code: str | None
    at: datetime


@router.get("/jobs/failed")
def failed_jobs(admin: Viewer, connection: Database) -> list[FailedJob]:
    """Crawls and probes that failed in the last 7 days, newest first."""
    with connection.cursor(row_factory=dict_row) as cursor:
        rows = cursor.execute(
            """
            select 'crawl' as kind, c.id, c.brand_id, b.domain, c.error_code,
              coalesce(c.finished_at, c.created_at) as at
            from crawls c join brands b on b.id = c.brand_id
            where c.status = 'failed' and c.created_at > now() - interval '7 days'
            union all
            select 'probe', r.id, r.brand_id, b.domain, r.error_code, r.created_at
            from probe_runs r join brands b on b.id = r.brand_id
            where r.status = 'failed' and r.created_at > now() - interval '7 days'
            order by at desc limit 100
            """
        ).fetchall()
    return [FailedJob(**row) for row in rows]


_RETRY = {
    "crawl": (
        "update crawls set status = 'queued', error_code = null, started_at = null,"
        " finished_at = null where id = %s and status = 'failed' returning id",
        jobs.CRAWL,
    ),
    "probe": (
        "update probe_runs set status = 'queued', error_code = null"
        " where id = %s and status = 'failed' returning id",
        jobs.MEASURE,
    ),
}


@router.post("/jobs/{kind}/{job_id}/retry", status_code=202, responses=responses(409, 503))
def retry_job(
    admin: Operator,
    connection: Database,
    queue: Annotated[jobs.Queue, Depends(jobs.get_queue)],
    kind: JobKind,
    job_id: UUID,
) -> None:
    """Queues a failed job again. A probe is a paid call: the spend caps still apply (BR-30)."""
    reset, job = _RETRY[kind]
    with connection.transaction():
        if connection.execute(reset, (job_id,)).fetchone() is None:
            raise problem(409, "not_failed", "This job is not failed, or was already retried.")
        _audit(connection, admin, "job.retry", kind, str(job_id), {})
    try:
        queue(job, str(job_id))
    except jobs.QueueUnavailableError:
        # The row stays queued; the stale-job checks pick it up, or the team retries later.
        raise problem(503, "queue_unavailable", "Saved, but the queue did not answer.") from None


# Alerts --------------------------------------------------------------------------------------


class Alert(BaseModel):
    id: int
    kind: str
    key: str
    message: str
    detail: dict[str, Any]
    occurrences: int
    first_at: datetime
    last_at: datetime


@router.get("/alerts")
def alerts(admin: Viewer, connection: Database) -> list[Alert]:
    with connection.cursor(row_factory=dict_row) as cursor:
        rows = cursor.execute(
            "select id, kind, key, message, detail, occurrences, first_at, last_at"
            " from ops_alerts where resolved_at is null order by last_at desc limit 100"
        ).fetchall()
    return [Alert(**row) for row in rows]


@router.post("/alerts/{alert_id}/resolve", status_code=204, responses=responses(409))
def resolve_alert(admin: Operator, connection: Database, alert_id: int) -> None:
    with connection.transaction():
        row = connection.execute(
            "update ops_alerts set resolved_at = now(), resolved_by = %s"
            " where id = %s and resolved_at is null returning kind",
            (admin.user_id, alert_id),
        ).fetchone()
        if row is None:
            raise problem(409, "not_open", "This alert is not open.")
        _audit(connection, admin, "alert.resolve", "ops_alert", str(alert_id), {"kind": row[0]})


# Feature flags -------------------------------------------------------------------------------


class Flag(BaseModel):
    key: str
    enabled: bool
    description: str
    updated_at: datetime


class FlagChange(BaseModel):
    enabled: bool


@router.get("/flags")
def flags(admin: Viewer, connection: Database) -> list[Flag]:
    with connection.cursor(row_factory=dict_row) as cursor:
        rows = cursor.execute(
            "select key, enabled, description, updated_at from feature_flags order by key"
        ).fetchall()
    return [Flag(**row) for row in rows]


@router.put("/flags/{key}")
def set_flag(
    admin: Operator,
    connection: Database,
    change: FlagChange,
    key: Annotated[str, Path(pattern=r"^[a-z][a-z0-9_]*$", max_length=100)],
) -> Flag:
    """Only flags that exist: a new flag comes with the code that reads it, in a migration."""
    with connection.transaction(), connection.cursor(row_factory=dict_row) as cursor:
        row = cursor.execute(
            "select enabled from feature_flags where key = %s for update", (key,)
        ).fetchone()
        if row is None:
            raise problem(404, "not_found", "No such flag.")
        flag = cursor.execute(
            "update feature_flags set enabled = %s, updated_by = %s where key = %s"
            " returning key, enabled, description, updated_at",
            (change.enabled, admin.user_id, key),
        ).fetchone()
        _audit(
            connection, admin, "flag.set", "feature_flag", key,
            {"from": row["enabled"], "to": change.enabled},
        )  # fmt: skip
    return Flag(**flag)  # type: ignore[arg-type]


# Credit adjustments --------------------------------------------------------------------------


class CreditAdjustment(BaseModel):
    credits: int = Field(ge=1, le=MAX_ADJUSTMENT)
    reason: str = Field(min_length=3, max_length=200)  # For the team. No personal data.
    idempotency_key: UUID  # One per form: a double click or a retry grants once.


class Granted(BaseModel):
    grant_id: UUID
    credits: int
    expires_at: datetime


@router.post("/users/{user_id}/credits", responses=responses(409))
def grant_credits(
    admin: Owner, connection: Database, user_id: UUID, adjustment: CreditAdjustment
) -> Granted:
    """Adds credits through the ledger (FR-10.7), valid for 12 months like a top-up."""
    now = datetime.now(UTC)
    with connection.transaction():
        if connection.execute("select from profiles where id = %s", (user_id,)).fetchone() is None:
            raise problem(404, "not_found", "No such user.")
        try:
            with connection.transaction():
                grant = connection.execute(
                    "select id, credits, expires_at"
                    " from private.grant_credits(%s, 'adjustment', %s, %s, %s, %s)",
                    (user_id, adjustment.credits, now, now + CREDIT_VALIDITY,
                     f"admin:{adjustment.idempotency_key}"),
                ).fetchone()  # fmt: skip
        except psycopg.errors.UniqueViolation:
            # The key was used for a different grant.
            raise problem(409, "key_reused", "This form was used for another grant.") from None
        if grant is None:
            raise RuntimeError("grant_credits returned nothing")
        grant_id, credits, expires_at = grant
        already = connection.execute(
            "select from audit_log where action = 'credits.grant' and detail->>'grant_id' = %s",
            (str(grant_id),),
        ).fetchone()
        if already is None:
            _audit(
                connection, admin, "credits.grant", "user", str(user_id),
                {"grant_id": str(grant_id), "credits": credits, "reason": adjustment.reason},
            )  # fmt: skip
    return Granted(grant_id=grant_id, credits=credits, expires_at=expires_at)


# Audit log and support -----------------------------------------------------------------------


class AuditEntry(BaseModel):
    id: int
    actor_id: UUID | None
    actor_email: str | None
    action: str
    target_type: str
    target_id: str | None
    detail: dict[str, Any]
    created_at: datetime


@router.get("/audit")
def audit(admin: Viewer, connection: Database) -> list[AuditEntry]:
    with connection.cursor(row_factory=dict_row) as cursor:
        rows = cursor.execute(
            "select a.id, a.actor_id, u.email as actor_email, a.action, a.target_type,"
            " a.target_id, a.detail, a.created_at"
            " from audit_log a left join auth.users u on u.id = a.actor_id"
            " order by a.id desc limit 100"
        ).fetchall()
    return [AuditEntry(**row) for row in rows]


class Ticket(BaseModel):
    id: UUID
    user_id: UUID
    email: str | None
    question: str
    status: str
    created_at: datetime


@router.get("/tickets")
def tickets(admin: Viewer, connection: Database) -> list[Ticket]:
    """Open support tickets. The assistant that opens them arrives later (M8)."""
    with connection.cursor(row_factory=dict_row) as cursor:
        rows = cursor.execute(
            "select t.id, t.user_id, u.email, t.question, t.status, t.created_at"
            " from support_tickets t left join auth.users u on u.id = t.user_id"
            " where t.status <> 'closed' order by t.created_at limit 100"
        ).fetchall()
    return [Ticket(**row) for row in rows]
