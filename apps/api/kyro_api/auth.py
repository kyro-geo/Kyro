"""Who is calling: checks the login token that Supabase Auth signed (SEC-1, D-023, D-031)."""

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


def user_id_of(token: str, settings: Settings) -> UUID:
    """The account in a valid token. Raises jwt.PyJWTError or ValueError for any other token."""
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
    return UUID(claims["sub"])


def token_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> UUID:
    if credentials is None:
        raise problem(401, "not_signed_in", "Log in to continue.")
    if not settings.supabase_url:
        raise problem(503, "sign_in_unavailable", "Sign-in is not set up on this server.")
    try:
        return user_id_of(credentials.credentials, settings)
    except jwt.PyJWKClientConnectionError:
        log.warning("login_keys_unavailable")
        raise problem(
            503, "sign_in_unavailable", "We can't check your login right now. Try again soon."
        ) from None
    except (jwt.PyJWTError, ValueError, TypeError, AttributeError):
        raise problem(401, "session_expired", "Your session has ended. Log in again.") from None


# Read as JSON, because the empty local database has fewer columns than a running sign-in service.
_ACCOUNT = """
select coalesce(email, '') <> ''
  and (case when account ? 'email_confirmed_at' then account ->> 'email_confirmed_at'
       else account ->> 'confirmed_at' end) is not null
from auth.users u cross join lateral to_jsonb(u) as account
where u.id = %s and account ->> 'deleted_at' is null
  and coalesce((account ->> 'banned_until')::timestamptz <= now(), true)
"""


def current_user(
    user_id: Annotated[UUID, Depends(token_user)],  # First: a bad token needs no database.
    connection: Database,
) -> UUID:
    """The signed-in account, which must still exist and have a confirmed email (BR-51)."""
    row = connection.execute(
        _ACCOUNT,
        (user_id,),
    ).fetchone()
    if row is None:
        raise problem(401, "session_expired", "This account no longer exists.")
    if not row[0]:
        raise problem(403, "email_not_verified", "Confirm your email address first.")
    return user_id


CurrentUser = Annotated[UUID, Depends(current_user)]
