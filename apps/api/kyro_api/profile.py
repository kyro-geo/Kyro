"""Settings: Profile, and Security & data (FR-10.1, FR-10.9, FR-10.19, BR-17).

Sessions, sign-in methods and the activity log are read from the sign-in service's own tables
(Supabase Auth), with the server's rights and always for the caller's account only. Ending a session
deletes it there: its refresh token stops working, and this API refuses its access token at once,
because every request checks that its session still exists (auth.py).
"""

from datetime import UTC, datetime
from typing import Annotated, Any, Literal
from uuid import UUID, uuid4
from zoneinfo import available_timezones

import psycopg
import structlog
from fastapi import APIRouter, Path
from psycopg.rows import dict_row
from pydantic import BaseModel, ConfigDict, Field, field_validator

from kyro_api import terms
from kyro_api.auth import CurrentCaller, CurrentUser, FirstStepCaller
from kyro_api.db import Database, user_transaction
from kyro_api.entitlements import FREE_SCAN, load
from kyro_api.errors import problem, responses

log = structlog.stdlib.get_logger(__name__)
router = APIRouter(prefix="/api/account", tags=["settings"])

Language = Literal["en", "ur", "ur_latn"]
Currency = Literal["PKR", "USD"]
ZONES = frozenset(available_timezones())


class AccountProfile(BaseModel):
    email: str
    display_name: str | None
    company: str | None
    country: str | None
    timezone: str
    language: Language
    currency: Currency  # From the country: PKR in Pakistan, otherwise USD.
    terms_accepted: bool  # False for accounts that never saw the sign-up form (D-113).
    needs_human_check: bool  # Before a new website is read: only accounts that do not pay.


class AccountProfileChange(BaseModel):
    """Only the fields sent are changed. An empty name or company clears it."""

    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, max_length=200)
    company: str | None = Field(default=None, max_length=200)
    country: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")
    timezone: str | None = None
    language: Language | None = None

    @field_validator("display_name", "company")
    @classmethod
    def _blank_is_none(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None

    @field_validator("timezone")
    @classmethod
    def _known_zone(cls, value: str | None) -> str | None:
        if value is not None and value not in ZONES:
            raise ValueError("Choose a time zone from the list.")
        return value


def _profile(connection: Database, user: CurrentUser) -> AccountProfile:
    with user_transaction(connection, user), connection.cursor(row_factory=dict_row) as cursor:
        row = cursor.execute(
            "select display_name, company, country, timezone, language from profiles where id = %s",
            (user,),
        ).fetchone()
    email = connection.execute("select email from auth.users where id = %s", (user,)).fetchone()
    if row is None or email is None:
        raise problem(404, "not_found", "This account has no profile.")
    return AccountProfile(
        email=email[0] or "",
        currency="PKR" if row["country"] == "PK" else "USD",
        terms_accepted=terms.accepted(connection, user),
        needs_human_check=load(connection, user).source in FREE_SCAN,
        **row,
    )


@router.get("/profile", operation_id="getProfile", responses=responses(401, 403, 404))
def get_profile(connection: Database, user: CurrentUser) -> AccountProfile:
    return _profile(connection, user)


@router.patch("/profile", operation_id="updateProfile", responses=responses(401, 403, 404, 422))
def update_profile(
    connection: Database, user: CurrentUser, change: AccountProfileChange
) -> AccountProfile:
    fields = {name: getattr(change, name) for name in change.model_fields_set}
    if fields.get("timezone", "") is None or fields.get("language", "") is None:
        raise problem(422, "required", "Time zone and language cannot be empty.")
    if fields:
        assignments = ", ".join(f"{name} = %({name})s" for name in fields)  # Names from the model.
        with user_transaction(connection, user):
            connection.execute(
                f"update profiles set {assignments} where id = %(id)s",  # noqa: S608
                fields | {"id": user},
            )
    return _profile(connection, user)


class AccountSession(BaseModel):
    id: UUID
    device: str
    started_at: datetime
    last_active_at: datetime
    current: bool


class AccountSignInMethod(BaseModel):
    provider: Literal["email", "google", "github"] | str
    email: str | None
    connected_at: datetime | None
    last_used_at: datetime | None


class AccountActivity(BaseModel):
    at: datetime
    event: str


class AccountSecurity(BaseModel):
    has_password: bool
    two_factor: bool  # Turned on with a code from an authenticator app (API-55).
    sign_in_methods: list[AccountSignInMethod]
    sessions: list[AccountSession]
    activity: list[AccountActivity]


_BROWSERS = (("Edg/", "Edge"), ("OPR/", "Opera"), ("Firefox/", "Firefox"), ("Chrome/", "Chrome"))
_SYSTEMS = (
    ("Windows", "Windows"),
    ("Android", "Android"),
    ("iPhone", "iPhone"),
    ("iPad", "iPad"),
    ("Mac OS X", "Mac"),
    ("Linux", "Linux"),
)


def device_of(user_agent: str | None) -> str:
    """A short name for a browser, such as "Chrome on Windows". Never shows the raw string."""
    agent = user_agent or ""
    browser = next((name for mark, name in _BROWSERS if mark in agent), None)
    if browser is None and "Safari/" in agent:
        browser = "Safari"
    system = next((name for mark, name in _SYSTEMS if mark in agent), None)
    if browser and system:
        return f"{browser} on {system}"
    return browser or system or "Unknown device"


_SIGN_IN_NAMES = {"email": "password", "google": "Google", "github": "GitHub"}
_EVENTS = {
    "user_signedup": "Account created",
    "logout": "Signed out",
    "user_updated_password": "Password changed",
    "user_modified": "Account details changed",
    "user_recovery_requested": "Password reset requested",
    "identity_unlinked": "Sign-in method removed",
    "factor_unenrolled": "Authenticator app removed",
    "mfa_code_login": "Code from the authenticator app accepted",
}
# Only the events above and sign-ins; token refreshes would bury them. The last 90 days.
_ACTIVITY = """
select created_at, payload ->> 'action', payload -> 'traits' ->> 'provider'
from auth.audit_log_entries
where created_at > now() - interval '90 days' and payload ->> 'actor_id' = %s
  and payload ->> 'action' = any(%s)
order by created_at desc
limit 20
"""


def _event(action: str, provider: str | None) -> str:
    if action == "login":
        return f"Signed in with {_SIGN_IN_NAMES.get(provider or 'email', provider or 'password')}"
    return _EVENTS[action]


@router.get("/security", operation_id="getSecurity", responses=responses(401, 403))
def get_security(connection: Database, caller: CurrentCaller) -> AccountSecurity:
    user = caller.user_id
    methods: list[Any] = connection.execute(
        "select provider, email, created_at, last_sign_in_at from auth.identities "
        "where user_id = %s order by created_at",
        (user,),
    ).fetchall()
    sessions: list[Any] = connection.execute(
        "select id, user_agent, created_at, "
        "coalesce(refreshed_at at time zone 'UTC', updated_at, created_at) "
        "from auth.sessions where user_id = %s and (not_after is null or not_after > now()) "
        "order by 4 desc nulls last limit 50",
        (user,),
    ).fetchall()
    # The sign-in service's log has no index on the account: never let it slow the page down.
    events: list[Any] = []
    try:
        with connection.transaction():
            connection.execute("set local statement_timeout = '2s'")
            events = connection.execute(_ACTIVITY, (str(user), ["login", *_EVENTS])).fetchall()
    except psycopg.errors.QueryCanceled:
        log.warning("activity_log_too_slow")
    two_factor = connection.execute(
        "select exists (select from auth.mfa_factors where user_id = %s and status = 'verified')",
        (user,),
    ).fetchone()
    now = datetime.now(UTC)
    return AccountSecurity(
        two_factor=bool(two_factor and two_factor[0]),
        has_password=any(row[0] == "email" for row in methods),
        sign_in_methods=[
            AccountSignInMethod(provider=p, email=e, connected_at=c, last_used_at=u)
            for p, e, c, u in methods
        ],
        sessions=[
            AccountSession(
                id=id,
                device=device_of(agent),
                started_at=started or now,
                last_active_at=active or started or now,
                current=id == caller.session_id,
            )
            for id, agent, started, active in sessions
        ],
        activity=[
            AccountActivity(at=at, event=_event(action, provider))
            for at, action, provider in events
        ],
    )


# Six digits can be guessed when nobody counts (D-114). Ten wrong codes in an hour are not a slip of
# the finger. This counts the tries made through Kyro's pages; for calls straight to the sign-in
# service only its own limit applies (the accepted risk in D-114).
CODE_TRIES_PER_HOUR = 10


@router.post(
    "/second-factor/attempts",
    status_code=204,
    operation_id="countCodeAttempt",
    responses=responses(401, 403, 429),
)
def count_code_attempt(connection: Database, caller: FirstStepCaller) -> None:
    """Counts one try at a code, before the web server passes it to the sign-in service."""
    now = datetime.now(UTC)
    allowed = connection.execute(
        "select private.use_allowance(%s, 'second_factor_try', %s, %s, 1, %s, %s)",
        (caller.user_id, now.strftime("%H"), now.date(), CODE_TRIES_PER_HOUR, str(uuid4())),
    ).fetchone()
    if not (allowed and allowed[0]):
        log.warning("second_factor_tries_used")
        raise problem(429, "too_many_codes", "Too many codes. Wait an hour, then try again.")


class SessionsEnded(BaseModel):
    ended: int


@router.delete(
    "/sessions/{session_id}",
    operation_id="endSession",
    responses=responses(401, 403, 404),
)
def end_session(
    connection: Database, caller: CurrentCaller, session_id: Annotated[UUID, Path()]
) -> SessionsEnded:
    """Signs out one device. Ending the current session signs this browser out too."""
    row = connection.execute(
        "delete from auth.sessions where id = %s and user_id = %s returning id",
        (session_id, caller.user_id),
    ).fetchone()
    if row is None:
        raise problem(404, "not_found", "This session has already ended.")
    return SessionsEnded(ended=1)


@router.post(
    "/sessions/end-others",
    operation_id="endOtherSessions",
    responses=responses(401, 403, 409),
)
def end_other_sessions(connection: Database, caller: CurrentCaller) -> SessionsEnded:
    """Sign out everywhere else: every session of this account except the caller's own."""
    if caller.session_id is None:
        raise problem(409, "no_session", "Sign in again, then try once more.")
    ended = connection.execute(
        "delete from auth.sessions where user_id = %s and id <> %s",
        (caller.user_id, caller.session_id),
    ).rowcount
    return SessionsEnded(ended=ended)
