"""Who is calling: checks the login token that Supabase Auth signed (SEC-1, D-023, D-031)."""

from dataclasses import dataclass
from functools import lru_cache
from typing import Annotated, Any
from uuid import UUID

import jwt
import structlog
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from kyro_api.db import Database
from kyro_api.errors import problem
from kyro_api.settings import Settings, get_settings

KEYS_TIMEOUT_SECONDS = 5

log = structlog.stdlib.get_logger(__name__)
_bearer = HTTPBearer(auto_error=False)


@lru_cache
def _hosted_keys(url: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(
        f"{url}/auth/v1/.well-known/jwks.json",
        cache_keys=True, lifespan=600, timeout=KEYS_TIMEOUT_SECONDS,
    )  # fmt: skip


@dataclass(frozen=True)
class Caller:
    """Who sent the request, and from which sign-in session (null in tokens without one)."""

    user_id: UUID
    session_id: UUID | None
    second_factor: bool = False  # This session gave a code from the authenticator app (D-114).


def user_id_of(token: str, settings: Settings) -> UUID:
    """The account in a valid token. Raises jwt.PyJWTError or ValueError for any other token."""
    return caller_of(token, settings).user_id


def caller_of(token: str, settings: Settings) -> Caller:
    """The account and session in a valid token. Raises jwt.PyJWTError or ValueError otherwise."""
    url = settings.supabase_url.rstrip("/")
    # The token never chooses how it is checked: a shared secret accepts HS256 and nothing else.
    key: Any = settings.supabase_jwt_secret.get_secret_value()
    algorithms = ["HS256"]
    if not key:
        key = _hosted_keys(url).get_signing_key_from_jwt(token).key
        algorithms = ["ES256", "RS256"]
    claims = jwt.decode(
        token, key, algorithms=algorithms, audience="authenticated", issuer=f"{url}/auth/v1",
        leeway=10, options={"require": ["exp", "sub", "aud", "iss"]},
    )  # fmt: skip
    if claims.get("role") != "authenticated" or claims.get("is_anonymous"):
        raise ValueError("not a customer's token")
    session = claims.get("session_id")
    return Caller(
        UUID(claims["sub"]), UUID(session) if session else None, claims.get("aal") == "aal2"
    )


def token_caller(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> Caller:
    if credentials is None:
        raise problem(401, "not_signed_in", "Log in to continue.")
    if not settings.supabase_url:
        raise problem(503, "sign_in_unavailable", "Sign-in is not set up on this server.")
    try:
        return caller_of(credentials.credentials, settings)
    except jwt.PyJWKClientConnectionError:
        log.warning("login_keys_unavailable")
        raise problem(
            503, "sign_in_unavailable", "We can't check your login right now. Try again soon."
        ) from None
    except (jwt.PyJWTError, ValueError, TypeError, AttributeError):
        raise problem(401, "session_expired", "Your session has ended. Log in again.") from None


# Read as JSON, because the empty local database has fewer columns than a running sign-in service.
# A session that was signed out (one device, or everywhere) ends at once, not when its token expires
# (FR-10.1, FR-10.19): the token's session must still exist. A token without a session_id is not
# from a signed-in person (GoTrue always sets it for them; other roles are refused above), so the
# check does not apply to it.
_ACCOUNT = """
select coalesce(email, '') <> ''
  and (case when account ? 'email_confirmed_at' then account ->> 'email_confirmed_at'
       else account ->> 'confirmed_at' end) is not null,
  %(session)s::uuid is null or exists (
    select from auth.sessions s
    where s.id = %(session)s and s.user_id = u.id and (s.not_after is null or s.not_after > now())
  ),
  exists (select from auth.mfa_factors f where f.user_id = u.id and f.status = 'verified')
from auth.users u cross join lateral to_jsonb(u) as account
where u.id = %(user)s and account ->> 'deleted_at' is null
  and coalesce((account ->> 'banned_until')::timestamptz <= now(), true)
"""


def _needs_code(caller: Caller, connection: Database) -> bool:
    """The account must still exist, have a confirmed email (BR-51) and a live session. True when it
    has two-factor sign-in and this session gave only the first factor."""
    row = connection.execute(
        _ACCOUNT, {"user": caller.user_id, "session": caller.session_id}
    ).fetchone()
    if row is None:
        raise problem(401, "session_expired", "This account no longer exists.")
    if not row[1]:
        raise problem(401, "session_expired", "Your session has ended. Log in again.")
    if not row[0]:
        raise problem(403, "email_not_verified", "Confirm your email address first.")
    return bool(row[2]) and not caller.second_factor


def first_step_caller(
    caller: Annotated[Caller, Depends(token_caller)],  # First: a bad token needs no database.
    connection: Database,
) -> Caller:
    """Only for the code step of sign-in: this caller may still owe the code. Every other route uses
    current_caller."""
    _needs_code(caller, connection)
    return caller


def current_caller(
    caller: Annotated[Caller, Depends(token_caller)], connection: Database
) -> Caller:
    """The signed-in account, with every factor it asks for (FR-10.1, D-114). The sign-in service
    gives out a token after the password alone, so the second factor is checked here."""
    if _needs_code(caller, connection):
        raise problem(
            403, "second_factor_required", "Enter the code from your authenticator app to continue."
        )
    return caller


def current_user(caller: Annotated[Caller, Depends(current_caller)]) -> UUID:
    return caller.user_id


CurrentUser = Annotated[UUID, Depends(current_user)]
CurrentCaller = Annotated[Caller, Depends(current_caller)]
FirstStepCaller = Annotated[Caller, Depends(first_step_caller)]
