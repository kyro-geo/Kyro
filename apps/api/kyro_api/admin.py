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

from kyro_api import entitlements, jobs, mail
from kyro_api.auth import CurrentUser
from kyro_api.db import Database
from kyro_api.errors import problem, responses
from kyro_api.logs import current_correlation_id
from kyro_api.measure.spend import NOT_A_CALL
from kyro_api.settings import Settings, get_settings
from kyro_api.support import MESSAGES, Lines, TicketMessage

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
    two_factor: bool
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
              exists (select from auth.mfa_factors f
                where f.user_id = p.id and f.status = 'verified') as two_factor,
              (select count(*) from brands b where b.user_id = p.id) as brands,
              (select coalesce(sum(e.amount), 0) from credit_entries e
                 join credit_grants g on g.id = e.grant_id
                 where e.user_id = p.id and g.revoked_at is null and g.valid_from <= now()
                   and g.expires_at > now()) as credits_left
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
              and coalesce(error_code, '') <> all(%s)
            group by 1, 2 order by 1 desc, 2
            """,
            (since, list(NOT_A_CALL)),
        ).fetchall()
        by_customer = cursor.execute(
            """
            select c.user_id, u.email, count(*) as calls, sum(c.cost_usd) as cost_usd
            from llm_calls c left join auth.users u on u.id = c.user_id
            where coalesce(c.spend_day, c.created_at::date) >= %s
              and coalesce(c.error_code, '') <> all(%s)
            group by 1, 2 order by 4 desc limit 20
            """,
            (since, list(NOT_A_CALL)),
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
                and coalesce(error_code, '') <> all(%(not_a_call)s)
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
            """,
            {"not_a_call": list(NOT_A_CALL)},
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


class Retried(BaseModel):
    kind: JobKind
    id: UUID  # The job that was queued: for a crawl, a new one.


def _retry_crawl(connection: psycopg.Connection[Any], crawl_id: UUID) -> UUID:
    """A new crawl of the same site, so it is the latest one and the stale check judges it fresh.

    The failed crawl stays as it was, as history. A crawl that a newer one has replaced is not
    retried: the newer one already answers for the site.
    """
    failed = connection.execute(
        "select c.brand_id, c.competitor_id, c.page_limit, b.user_id from crawls c"
        " join brands b on b.id = c.brand_id where c.id = %s and c.status = 'failed'",
        (crawl_id,),
    ).fetchone()
    if failed is None:
        raise problem(409, "not_failed", "This job is not failed.")
    brand_id, competitor_id, page_limit, owner = failed
    # The same lock as a customer's own scan (brands.start_crawl).
    connection.execute("select private.lock_account(%s)", (owner,))
    newer = connection.execute(
        "select from crawls where brand_id = %s and competitor_id is not distinct from %s"
        " and created_at > (select created_at from crawls where id = %s)",
        (brand_id, competitor_id, crawl_id),
    ).fetchone()
    if newer is not None:
        raise problem(409, "superseded", "A newer scan of this site exists.")
    try:
        with connection.transaction():
            row = connection.execute(
                "insert into crawls (brand_id, competitor_id, trigger, page_limit)"
                " values (%s, %s, 'manual', %s) returning id",
                (brand_id, competitor_id, page_limit),
            ).fetchone()
    except psycopg.errors.UniqueViolation:
        raise problem(409, "already_scanning", "This site is being read already.") from None
    assert row is not None  # noqa: S101 - insert ... returning always returns a row.
    return UUID(str(row[0]))


def _retry_probe(connection: psycopg.Connection[Any], run_id: UUID) -> UUID:
    """The same run, reset as the weekly queue resets one (measure/run.py queue_week)."""
    row = connection.execute(
        """
        update probe_runs r set status = 'queued', error_code = null, attempts = 0,
          queued_at = now()
        where r.id = %s and r.status = 'failed'
          and exists (select from prompts p where p.id = r.prompt_id and p.status = 'active')
        returning r.id
        """,
        (run_id,),
    ).fetchone()
    if row is None:
        raise problem(409, "not_failed", "This job is not failed, or its question is paused.")
    return run_id


@router.post("/jobs/{kind}/{job_id}/retry", status_code=202, responses=responses(409, 503))
def retry_job(
    admin: Operator,
    connection: Database,
    queue: Annotated[jobs.Queue, Depends(jobs.get_queue)],
    kind: JobKind,
    job_id: UUID,
) -> Retried:
    """Queues a failed job again. A probe is a paid call: the spend caps still apply (BR-30).

    A retry started by the team does not use the customer's daily scans.
    """
    with connection.transaction():
        queued = (
            _retry_crawl(connection, job_id)
            if kind == "crawl"
            else _retry_probe(connection, job_id)
        )
        detail = {"queued": str(queued)} if queued != job_id else {}
        _audit(connection, admin, "job.retry", kind, str(job_id), detail)
    try:
        queue(jobs.CRAWL if kind == "crawl" else jobs.MEASURE, str(queued))
    except jobs.QueueUnavailableError:
        if kind == "crawl":
            # As a customer's scan (brands._send_crawl): fail it now, so it does not block the
            # customer's next scan for 20 minutes. The team can retry it once the queue is back.
            connection.execute(
                "update crawls set status = 'failed', error_code = 'queue_unavailable',"
                " finished_at = now() where id = %s",
                (queued,),
            )
        # A probe stays queued: the weekly queue sends it again while its week is current.
        raise problem(503, "queue_unavailable", "The queue did not answer. Retry later.") from None
    return Retried(kind=kind, id=queued)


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


# A fixed list: the audit log can never be edited or erased, so it takes no free text (D-038).
Reason = Literal["goodwill", "outage", "billing_error", "support_case", "test"]


class CreditAdjustment(BaseModel):
    credits: int = Field(ge=1, le=MAX_ADJUSTMENT)
    reason: Reason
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


class SecondFactorRemoved(BaseModel):
    sessions_ended: int


@router.post("/users/{user_id}/second-factor/remove", responses=responses(409))
def remove_second_factor(admin: Owner, connection: Database, user_id: UUID) -> SecondFactorRemoved:
    """For a customer who lost the phone (D-114). Check who asks first: docs/runbooks. The account
    loses its password too, so whoever asked needs the mailbox (a reset link) or the Google or
    GitHub sign-in; an old, known password opens nothing. Every session ends."""
    with connection.transaction():
        if connection.execute("select from profiles where id = %s", (user_id,)).fetchone() is None:
            raise problem(404, "not_found", "No such user.")
        removed = connection.execute(
            "delete from auth.mfa_factors where user_id = %s and status = 'verified'", (user_id,)
        ).rowcount
        if not removed:
            raise problem(409, "no_second_factor", "This account has no two-factor sign-in.")
        # As for an account that never had one. "Forgot password?" sets a new one.
        connection.execute(
            "update auth.users set encrypted_password = '' where id = %s", (user_id,)
        )
        ended = connection.execute(
            "delete from auth.sessions where user_id = %s", (user_id,)
        ).rowcount
        _audit(
            connection, admin, "second_factor.remove", "user", str(user_id),
            {"sessions_ended": ended},
        )  # fmt: skip
    return SecondFactorRemoved(sessions_ended=ended)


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
    by_assistant: bool  # The assistant could not answer it (BR-33).
    messages: list[TicketMessage]


@router.get("/tickets")
def tickets(admin: Viewer, connection: Database) -> list[Ticket]:
    """The tickets that are not closed: those that wait for the team first, oldest first."""
    with connection.cursor(row_factory=dict_row) as cursor:
        rows = cursor.execute(
            f"select t.id, t.user_id, u.email, t.question, t.status, t.created_at, {MESSAGES},"  # noqa: S608
            " t.assistant_context <> '[]' as by_assistant"
            " from support_tickets t left join auth.users u on u.id = t.user_id"
            " where t.status <> 'closed' order by t.status <> 'open', t.created_at limit 100"
        ).fetchall()
    return [Ticket.model_validate(row) for row in rows]


class TicketAnswer(Lines):
    body: str = Field(min_length=1, max_length=5000)


def _ticket(connection: psycopg.Connection[Any], ticket_id: UUID) -> UUID:
    """The customer of a ticket that is not closed. Locks it until the transaction ends."""
    row = connection.execute(
        "select user_id, status from support_tickets where id = %s for update", (ticket_id,)
    ).fetchone()
    if row is None:
        raise problem(404, "not_found", "No such ticket.")
    if row[1] == "closed":
        raise problem(409, "ticket_closed", "This ticket is closed.")
    return UUID(str(row[0]))


@router.post("/tickets/{ticket_id}/answer", status_code=204, responses=responses(400, 409))
def answer_ticket(
    admin: Operator, connection: Database, ticket_id: UUID, body: TicketAnswer
) -> None:
    """Answers the customer, who gets an email that says so. The audit log holds no text."""
    with connection.transaction():
        customer = _ticket(connection, ticket_id)
        same = connection.execute(
            "select body from ticket_messages where ticket_id = %s and author = 'team' "
            "and created_at > now() - interval '1 minute' order by created_at desc limit 1",
            (ticket_id,),
        ).fetchone()
        if same is not None and same[0] == body.body:
            return  # A second click.
        message = connection.execute(
            "insert into ticket_messages (user_id, ticket_id, author, body) "
            "values (%s, %s, 'team', %s) returning id",
            (customer, ticket_id, body.body),
        ).fetchone()
        connection.execute(
            "update support_tickets set status = 'answered' where id = %s", (ticket_id,)
        )
        mail.queue(connection, customer, "support_answer", f"{ticket_id}:{message and message[0]}")
        _audit(connection, admin, "ticket.answer", "ticket", str(ticket_id), {})


@router.post("/tickets/{ticket_id}/close", status_code=204, responses=responses(409))
def close_ticket(admin: Operator, connection: Database, ticket_id: UUID) -> None:
    with connection.transaction():
        _ticket(connection, ticket_id)
        connection.execute(
            "update support_tickets set status = 'closed' where id = %s", (ticket_id,)
        )
        _audit(connection, admin, "ticket.close", "ticket", str(ticket_id), {})
