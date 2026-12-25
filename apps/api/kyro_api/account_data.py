"""Export my data and Delete account (API-40, FR-10.19, BR-17, NFR privacy, D-078).

The export is every row Kyro keeps for the account, from the tables listed below, as JSON. It
leaves out what is not the customer's data or would be unsafe to hand out: Google tokens, OAuth
states, Kyro's own cost records and delivery logs, and embedding vectors (numbers derived from the
customer's text, which is itself included).

Deleting the account first stops any Stripe subscription at once, so nothing is billed after the
account is gone, then deletes the sign-in user; every customer table cascades from it. Invoices
stay without the user, because the accounts need the amounts (they hold no address or card).
"""

import json
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

import structlog
from fastapi import APIRouter
from fastapi.responses import Response
from psycopg import sql
from pydantic import BaseModel

from kyro_api.auth import CurrentUser
from kyro_api.billing.routes import StripeDep
from kyro_api.billing.stripe import StripeClient, StripeError
from kyro_api.db import Database
from kyro_api.errors import problem, responses

log = structlog.stdlib.get_logger(__name__)
router = APIRouter(prefix="/api/account", tags=["settings"])

# Tables with the account's own rows. The owner column is user_id, or brand_id for a brand's rows.
BY_USER = (
    "profiles", "brands", "subscriptions", "subscription_add_ons", "invoices", "credit_grants",
    "credit_reservations", "credit_entries", "usage_events", "payment_orders", "support_tickets",
    "ticket_messages", "billing_customers", "notification_preferences",
    "terms_acceptances",
)  # fmt: skip
BY_BRAND = (
    "competitors", "competitor_rejections", "crawls", "pages", "passages", "readiness_reports",
    "prompts", "probe_runs", "mentions", "citations", "claims", "scores", "sov_snapshots",
    "spot_checks", "topic_gaps", "topic_gap_counts", "prompt_coverage", "page_diagnostics",
    "diagnosis_runs", "evidence_items", "tasks", "task_events", "drafts", "edits", "change_sets",
    "article_drafts", "article_versions", "generated_content", "holdout_groups", "verdicts",
    "opt_jobs", "google_connections", "ga4_daily", "ga4_metrics", "gsc_daily", "gsc_metrics",
    "gsc_countries", "github_connections",
)  # fmt: skip
_SKIPPED_TYPES = {"vector", "bytea", "tsvector"}
_SKIPPED_NAMES = ("token", "secret", "password")


def _columns(connection: Database, table: str) -> list[str]:
    rows = connection.execute(
        "select column_name, udt_name from information_schema.columns "
        "where table_schema = 'public' and table_name = %s order by ordinal_position",
        (table,),
    ).fetchall()
    return [
        name for name, kind in rows
        if kind not in _SKIPPED_TYPES and not any(word in name for word in _SKIPPED_NAMES)
    ]  # fmt: skip


def _plain(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, (UUID, Decimal)):
        return str(value)
    return value


def export_rows(connection: Database, user: UUID) -> dict[str, list[dict[str, Any]]]:
    found: dict[str, list[dict[str, Any]]] = {}
    for table in BY_USER + BY_BRAND:
        columns = _columns(connection, table)
        if not columns:
            continue
        where = (
            sql.SQL("id = %s") if table == "profiles"
            else sql.SQL("user_id = %s") if table in BY_USER
            else sql.SQL("brand_id in (select id from brands where user_id = %s)")
        )  # fmt: skip
        query = sql.SQL("select {} from {} where {}").format(
            sql.SQL(", ").join(map(sql.Identifier, columns)), sql.Identifier(table), where
        )
        rows = connection.execute(query, (user,)).fetchall()
        found[table] = [
            {name: _plain(value) for name, value in zip(columns, row, strict=True)} for row in rows
        ]
    return found


@router.get("/export", operation_id="exportAccount", responses=responses(401, 403))
def export_account(user: CurrentUser, connection: Database) -> Response:
    """API-40, BR-17: a copy of the account's stored data, as one JSON file."""
    email = connection.execute("select email from auth.users where id = %s", (user,)).fetchone()
    body = {
        "exported_at": datetime.now(UTC).isoformat(),
        "account": {"id": str(user), "email": email[0] if email else None},
        "note": "Every row Kyro keeps for this account. Google tokens and embedding vectors are "
        "left out.",
        "tables": export_rows(connection, user),
    }
    log.info("account_exported")
    day = datetime.now(UTC).date().isoformat()
    return Response(
        json.dumps(body, ensure_ascii=False, default=str, indent=1),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="kyro-export-{day}.json"'},
    )


class DeleteRequest(BaseModel):
    confirm: str  # The brand's domain, or the email address when there is no brand (FR-10.19).


def _expected(connection: Database, user: UUID) -> set[str]:
    domains = connection.execute(
        "select lower(domain) from brands where user_id = %s", (user,)
    ).fetchall()
    if domains:
        return {row[0] for row in domains}
    email = connection.execute(
        "select lower(email) from auth.users where id = %s", (user,)
    ).fetchone()
    return {email[0]} if email and email[0] else set()


_OVER = ("canceled", "incomplete_expired")


def _stop_stripe(connection: Database, user: UUID, stripe: StripeClient | None) -> int:
    """Cancels every Stripe subscription of the account, then checks with Stripe that none still
    bills. Covers one whose webhook has not arrived yet (listed by the Stripe customer). Raises
    StripeError when any step fails or a subscription is still running, so nothing is deleted."""
    known = {row[0] for row in connection.execute(
        "select provider_subscription_id from subscriptions where user_id = %s "
        "and provider = 'stripe' and provider_subscription_id is not null",
        (user,),
    ).fetchall()}  # fmt: skip
    customers = [row[0] for row in connection.execute(
        "select customer_id from billing_customers where user_id = %s and provider = 'stripe'",
        (user,),
    ).fetchall()]  # fmt: skip
    if not known and not customers:
        return 0
    if stripe is None:
        raise StripeError("payments_not_set_up", status=503)

    def running() -> set[str]:
        found: set[str] = set()
        for customer in customers:
            page = stripe.get("/v1/subscriptions", {"customer": customer, "status": "all",
                                                    "limit": 100})  # fmt: skip
            if page.get("has_more"):
                raise StripeError("stripe_too_many_subscriptions")
            found |= {
                str(item["id"]) for item in page.get("data") or []
                if item.get("status") not in _OVER
            }  # fmt: skip
        for subscription in known - found:
            if stripe.get(f"/v1/subscriptions/{subscription}").get("status") not in _OVER:
                found.add(subscription)
        return found

    live = running()
    for subscription in sorted(live):
        try:
            stripe.delete(f"/v1/subscriptions/{subscription}", {},
                          key=f"delete-account:{subscription}")  # fmt: skip
        except StripeError as error:
            if error.code != "stripe_refused_request":
                raise
            # A refusal can mean "already cancelled" or a bad key: Stripe's own answer decides.
    if running():
        raise StripeError("stripe_still_billing")
    return len(live)


@router.post("/delete", operation_id="deleteAccount", status_code=204,
             responses=responses(400, 401, 403, 502, 503))  # fmt: skip
def delete_account(
    body: DeleteRequest, user: CurrentUser, connection: Database, stripe: StripeDep
) -> None:
    """BR-17: permanent. Stops a Stripe subscription first; if Stripe cannot be reached, nothing
    is deleted and the customer is asked to try again."""
    if body.confirm.strip().lower() not in _expected(connection, user):
        raise problem(400, "confirm_mismatch", "That does not match. Type it exactly as shown.")
    try:
        stopped = _stop_stripe(connection, user, stripe)
    except StripeError as error:
        raise problem(error.status, error.code, "We could not stop your paid plan. Nothing was "
                      "deleted; try again in a moment.") from None  # fmt: skip
    with connection.transaction():
        connection.execute("delete from auth.users where id = %s", (user,))
    log.info("account_deleted", stopped_subscriptions=stopped)
