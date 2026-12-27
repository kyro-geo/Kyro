"""Brands of one account: the list for Settings > Brands and the switcher, and deleting a brand
(FR-10.13, BR-47, UC-33, FT-100, FT-113, D-093).

On Agency the brands share one pool of tracked questions and one pool of credits. Both are counted
for the account, never for one brand: questions in `brands.questions_elsewhere` and the plan
change job, credits in the account's ledger. This module only reads those pools for the screen.
"""

from typing import Annotated, Any, Literal
from uuid import UUID

import psycopg
import structlog
from fastapi import APIRouter, Path
from pydantic import BaseModel, ConfigDict, Field

from kyro_api.auth import CurrentUser
from kyro_api.db import Database, read_as_user, user_transaction
from kyro_api.entitlements import load
from kyro_api.errors import problem, responses
from kyro_api.google import store as google_store
from kyro_api.google.routes import GoogleServices

log = structlog.stdlib.get_logger(__name__)
router = APIRouter(prefix="/api", tags=["brands"])
Connection = psycopg.Connection[Any]


class BrandLine(BaseModel):
    id: UUID
    domain: str
    name: str | None
    status: Literal["setup", "active", "archived"]
    # Archived by a smaller plan: it returns, with its history, on re-upgrade (FR-10.13).
    returns_on_upgrade: bool
    questions: int  # Suggested and active questions: what the pool counts.
    competitors: int
    measured: bool  # False until the first results arrive ("first measurement in progress").


class Pool(BaseModel):
    used: int
    limit: int | None  # None: no limit.


class BrandOverview(BaseModel):
    brands: list[BrandLine]
    brand_slots: Pool  # Live brands against the plan's brands.
    questions: Pool  # One pool for every live brand of the account (BR-47).
    credits_pooled: bool  # Credits are always the account's; true when it has several brands.


_LINES = """
select b.id, b.domain, b.name, b.status,
  coalesce(b.archive_reason = 'plan_limit', false) as returns_on_upgrade,
  (select count(*) from prompts p where p.brand_id = b.id
     and p.status in ('suggested', 'active'))::int as questions,
  (select count(*) from competitors c where c.brand_id = b.id
     and c.status = 'active')::int as competitors,
  exists (select 1 from probe_runs r
     where r.brand_id = b.id and r.status = 'succeeded')
     -- Or its answers are older than the plan's history (D-139).
     or (b.status = 'active' and not exists (select from probe_runs r where r.brand_id = b.id))
     as measured
from brands b
where b.archived_at is null or (b.archive_reason = 'plan_limit'
  -- As billing.plans._fit_brands: a domain live again under another brand never returns.
  and not exists (select 1 from brands o where o.user_id = b.user_id and o.domain = b.domain
    and o.archived_at is null))
order by b.archived_at nulls first, b.created_at
"""


@router.get("/account/brands", operation_id="getBrandOverview", responses=responses(401, 403))
def brand_overview(user: CurrentUser, connection: Database) -> BrandOverview:
    """Settings > Brands and the brand switcher. Read with the customer's rights (RLS)."""
    rights = load(connection, user)
    rows = read_as_user(connection, user, _LINES)
    lines = [BrandLine.model_validate(row) for row in rows]
    live = [line for line in lines if line.status != "archived"]
    return BrandOverview(
        brands=lines,
        brand_slots=Pool(used=len(live), limit=rights.limit("brands")),
        questions=Pool(used=sum(line.questions for line in live), limit=rights.limit("questions")),
        credits_pooled=len(live) > 1,
    )


class DeleteBrand(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    domain: str = Field(min_length=1, max_length=253)


def _typed(value: str) -> str:
    value = value.lower().removeprefix("https://").removeprefix("http://").rstrip("/")
    return value.removeprefix("www.")


@router.post(
    "/brands/{brand_id}/delete",
    status_code=204,
    operation_id="deleteBrand",
    responses=responses(400, 401, 402, 403, 404),
)
def delete_brand(
    user: CurrentUser,
    connection: Database,
    google: GoogleServices,
    body: DeleteBrand,
    brand_id: Annotated[UUID, Path()],
) -> None:
    """FR-10.13: on a plan with more than one brand, and only after the owner types the brand's
    domain. The brand leaves the switcher and
    frees its slot and its questions in the pool. Its history stays archived, never restored by an
    upgrade, until the retention job may delete (Q-018, D-093). Kyro's Google and GitHub access for
    it ends now: the stored Google token and imported Google data are deleted."""
    with user_transaction(connection, user):
        row = connection.execute(
            "select domain from brands where id = %s and archived_at is null", (brand_id,)
        ).fetchone()
    if row is None:
        raise problem(404, "brand_not_found", "We can't find this brand.")
    rights = load(connection, user)
    if (rights.limit("brands") or 0) == 1:
        # A one-brand plan keeps its measured brand: deleting it and adding another would start
        # a new first measurement each time (D-093).
        bigger = next((p for p in rights.catalog if (p.limits.get("brands") or 0) > 1), None)
        raise problem(
            402, "plan_required", "Deleting a brand starts on a plan with several brands.",
            required_plan=bigger.id if bigger else None,
        )  # fmt: skip
    if _typed(body.domain) != _typed(row[0]):
        raise problem(400, "domain_mismatch", f"Type {row[0]} to delete this brand.")
    with connection.transaction():
        # The same lock as adding a brand and changing plans, so they wait for each other.
        connection.execute("select private.lock_account(%s)", (user,))
        archived = connection.execute(
            "update brands set status = 'archived', archived_at = now(), archive_reason = 'user' "
            "where id = %s and user_id = %s and archived_at is null returning id",
            (brand_id, user),
        ).fetchone()
        if archived is None:
            raise problem(404, "brand_not_found", "We can't find this brand.")
        connection.execute("delete from github_connections where brand_id = %s", (brand_id,))
        # Work already queued for it stops here: a worker that picks it up finds it failed.
        connection.execute(
            "update probe_runs set status = 'failed', error_code = 'brand_deleted' "
            "where brand_id = %s and status in ('queued', 'running')",
            (brand_id,),
        )
        connection.execute(
            "update crawls set status = 'failed', error_code = 'brand_deleted', "
            "finished_at = now() where brand_id = %s and status in ('queued', 'running')",
            (brand_id,),
        )
    log.info("brand_deleted", brand_id=str(brand_id))
    try:
        google_store.forget(connection, google, brand_id, delete_data=True)
    except Exception:
        # The brand stays deleted, but its Google token may remain: the error alert asks the team
        # to disconnect it from the admin console (BACKLOG: a sweep for such tokens, D-093).
        log.exception("brand_deleted_google_not_forgotten", brand_id=str(brand_id))
