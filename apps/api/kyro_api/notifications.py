"""Notification preferences and one-click unsubscribe (FR-10.18, API-52, FR-8.2, D-080, D-083).

Every email except billing ones has a switch, and every such email carries a signed link that
turns its switch off without signing in (RFC 8058 one-click). Billing emails cannot be turned off
on paid plans. The server alone records a bounced or complained address (Resend's webhook), which
stops every email except billing ones.

A switch is listed with `available: false` while the email it controls is not built, so the screen
shows no switch that does nothing (D-080).
"""

import base64
import hashlib
import hmac
import re
from typing import Annotated, Any, Literal, get_args
from uuid import UUID

import psycopg
import structlog
from fastapi import APIRouter, Depends
from psycopg.rows import dict_row
from pydantic import BaseModel, ConfigDict, StrictBool

from kyro_api.auth import CurrentUser
from kyro_api.brands import limits
from kyro_api.db import Database, user_transaction
from kyro_api.errors import problem, responses
from kyro_api.settings import Settings, get_settings

log = structlog.stdlib.get_logger(__name__)
router = APIRouter(prefix="/api", tags=["notifications"])
SettingsDep = Annotated[Settings, Depends(get_settings)]

Switch = Literal[
    "weekly_email",
    "pdf_report",
    "alert_real_change",
    "alert_fix_verified",
    "alert_new_competitor_page",
    "alert_broken_connection",
    "alert_usage_limit",
]
SWITCHES: tuple[Switch, ...] = (
    "weekly_email", "pdf_report", "alert_real_change", "alert_fix_verified",
    "alert_new_competitor_page", "alert_broken_connection", "alert_usage_limit",
)  # fmt: skip
# The plan feature each switch needs (FR-10.18); None: every plan.
GATE: dict[Switch, str | None] = {
    "weekly_email": "weekly_email",
    "pdf_report": "pdf_report",
    "alert_real_change": None,
    "alert_fix_verified": None,
    "alert_new_competitor_page": "new_competitor_pages",
    "alert_broken_connection": None,
    "alert_usage_limit": None,
}
# Emails that exist today (kyro_api.weekly). The others are stored, so they start right when they
# are built; no switch may promise an email that is never sent (D-080).
BUILT: frozenset[Switch] = frozenset(
    {
        "weekly_email",
        "pdf_report",
        "alert_new_competitor_page",
        "alert_real_change",
        "alert_usage_limit",
    }
)


class Preference(BaseModel):
    id: Switch
    on: bool
    available: bool  # False while the email it controls is not built (D-080).
    required_plan: str | None  # The plan that unlocks it, when this account's plan does not.


class Notifications(BaseModel):
    preferences: list[Preference]
    billing_always_on: bool  # True on a paid plan: billing emails cannot be turned off.
    undeliverable: Literal["bounced", "complained"] | None


class Change(BaseModel):
    model_config = ConfigDict(extra="forbid")
    weekly_email: StrictBool | None = None
    pdf_report: StrictBool | None = None
    alert_real_change: StrictBool | None = None
    alert_fix_verified: StrictBool | None = None
    alert_new_competitor_page: StrictBool | None = None
    alert_broken_connection: StrictBool | None = None
    alert_usage_limit: StrictBool | None = None


def _stored(connection: psycopg.Connection[Any], user: UUID) -> dict[str, Any]:
    with connection.cursor(row_factory=dict_row) as cursor:
        row = cursor.execute(
            "select * from notification_preferences where user_id = %s", (user,)
        ).fetchone()
    return dict(row) if row else {}


def _answer(connection: Database, user: UUID) -> Notifications:
    rights = limits(connection, user)
    with user_transaction(connection, user):
        stored = _stored(connection, user)
    prefs = []
    for switch in SWITCHES:
        gate = GATE[switch]
        required = None
        if gate and not rights.allows(gate):
            required = next(
                (p.id for p in rights.catalog if p.rank > rights.plan.rank
                 and p.features.get(gate) not in (False, None)), None,
            )  # fmt: skip
        prefs.append(Preference(
            id=switch, on=bool(stored.get(switch, True)), available=switch in BUILT,
            required_plan=required,
        ))  # fmt: skip
    undeliverable = stored.get("undeliverable")
    return Notifications(
        preferences=prefs,
        billing_always_on=rights.plan.rank > 0,
        undeliverable=undeliverable if undeliverable in ("bounced", "complained") else None,
    )


@router.get("/account/notifications", operation_id="getNotifications",
            responses=responses(401, 403))  # fmt: skip
def get_notifications(user: CurrentUser, connection: Database) -> Notifications:
    """API-52."""
    return _answer(connection, user)


@router.put("/account/notifications", operation_id="setNotifications",
            responses=responses(400, 401, 402, 403))  # fmt: skip
def set_notifications(body: Change, user: CurrentUser, connection: Database) -> Notifications:
    """API-52: saves only what was sent. Turning a switch off is always allowed; turning on one
    that the plan does not include is refused with 402 and the plan that has it (BR-46)."""
    changes: dict[Switch, bool] = {
        switch: on for switch in SWITCHES if (on := getattr(body, switch)) is not None
    }
    rights = limits(connection, user)
    for switch, on in changes.items():
        gate = GATE[switch]
        if on and gate:
            rights.require(gate)
    if changes:
        columns = list(changes)
        with user_transaction(connection, user):
            connection.execute(
                f"insert into notification_preferences (user_id, {', '.join(columns)}) "  # noqa: S608 - names from the model
                f"values (%s{', %s' * len(columns)}) on conflict (user_id) do update set "
                + ", ".join(f"{c} = excluded.{c}" for c in columns),
                (user, *changes.values()),
            )
    return _answer(connection, user)


# One-click unsubscribe (RFC 8058) ---------------------------------------------------------------

Scope = Literal[
    "weekly_email",
    "pdf_report",
    "alert_new_competitor_page",
    "alert_real_change",
    "alert_usage_limit",
    "all",
]
_VERSION = "u1"
_HEX = re.compile(r"[0-9a-f]{32}")
_SIGNATURE = re.compile(r"[A-Za-z0-9_-]{43}")


def _mac(key: str, user: UUID, scope: str) -> str:
    digest = hmac.new(key.encode(), f"{_VERSION}:{user}:{scope}".encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode()


def unsubscribe_token(key: str, user: UUID, scope: Scope) -> str:
    """No expiry: an unsubscribe link must keep working (RFC 8058). Changing the key voids all."""
    if not key:
        raise ValueError("EMAIL_TOKEN_KEY is not set")
    return f"{_VERSION}.{user.hex}.{scope}.{_mac(key, user, scope)}"


def read_token(key: str, token: str) -> tuple[UUID, Scope] | None:
    if not key or len(token) > 200:
        return None
    parts = token.split(".")
    if len(parts) != 4 or parts[0] != _VERSION or parts[2] not in get_args(Scope):
        return None
    # One spelling only, and ASCII before compare_digest (it raises on other text).
    if not _HEX.fullmatch(parts[1]) or not _SIGNATURE.fullmatch(parts[3]):
        return None
    user = UUID(hex=parts[1])
    if not hmac.compare_digest(parts[3], _mac(key, user, parts[2])):
        return None
    return user, parts[2]  # type: ignore[return-value]


class Unsubscribe(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str


class Unsubscribed(BaseModel):
    scope: Scope


@router.post("/email/unsubscribe", operation_id="unsubscribe", responses=responses(400, 503))
def unsubscribe(body: Unsubscribe, connection: Database, settings: SettingsDep) -> Unsubscribed:
    """Public: the signed token is the authority. Idempotent; billing emails are not affected."""
    key = settings.email_token_key.get_secret_value()
    if not key:
        # A deploy without the key: real links must not be called broken, and the team must see it.
        log.error("email_token_key_missing")
        raise problem(503, "unsubscribe_unavailable", "Unsubscribing is not available right now.")
    found = read_token(key, body.token)
    if found is None:
        raise problem(400, "invalid_link", "This unsubscribe link is not valid.")
    user, scope = found
    columns: list[str] = list(SWITCHES) if scope == "all" else [scope]
    with connection.transaction():
        # A deleted account has no profile: nothing to change, and the answer says nothing more.
        connection.execute(
            f"insert into notification_preferences (user_id, {', '.join(columns)}) "  # noqa: S608 - fixed names
            f"select id{', false' * len(columns)} from profiles where id = %s "
            "on conflict (user_id) do update set " + ", ".join(f"{c} = false" for c in columns),
            (user,),
        )
    log.info("email_unsubscribed", scope=scope)
    return Unsubscribed(scope=scope)
