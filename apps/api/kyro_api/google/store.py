"""Kyro's side of a Google consent: the encrypted refresh token and the brand's connections (D-052).

Used by the API routes and the daily import. Works with the server's rights: callers check first
that the brand belongs to the user.
"""

from dataclasses import dataclass
from functools import lru_cache
from typing import Any
from uuid import UUID

import psycopg
import structlog

from kyro_api.google.data import GoogleData
from kyro_api.google.oauth import PRODUCT_SCOPES, ConsentRevokedError, GoogleOAuth, Grant
from kyro_api.google.tokens import TokenBox, TokenUnreadableError
from kyro_api.settings import Settings

log = structlog.stdlib.get_logger(__name__)
Connection = psycopg.Connection[Any]
CALLBACK_PATH = "/settings/google/callback"

METRIC_TABLES = {
    "ga4": ("ga4_daily", "ga4_metrics"),
    "gsc": ("gsc_daily", "gsc_countries", "gsc_metrics"),
}


class NotConnectedError(Exception):
    """The brand has no Google consent."""


class ReconnectError(Exception):
    """The consent was revoked or expired, or its token cannot be read: connect again."""


@dataclass(frozen=True)
class Google:
    oauth: GoogleOAuth
    box: TokenBox
    data: GoogleData


@lru_cache
def _build(client_id: str, secret: str, keys: str, site_url: str) -> Google:
    redirect = site_url.rstrip("/") + CALLBACK_PATH
    return Google(GoogleOAuth(client_id, secret, redirect), TokenBox(keys), GoogleData())


def google_for(settings: Settings) -> Google | None:
    """None until the team has set the client and the token key (Q-015)."""
    secret = settings.google_data_client_secret.get_secret_value()
    keys = settings.google_token_keys.get_secret_value()
    if not (settings.google_data_client_id and secret and keys):
        return None
    return _build(settings.google_data_client_id, secret, keys, settings.site_url)


def products_of(scopes: frozenset[str] | list[str]) -> list[str]:
    return [product for product, scope in PRODUCT_SCOPES.items() if scope in scopes]


def save_grant(connection: Connection, google: Google, brand_id: UUID, grant: Grant) -> list[str]:
    """Stores the new consent and returns the products it reaches. A product the customer unticked
    loses its connection; its imported history stays. A product that had a property keeps it."""
    products = products_of(grant.scopes)
    key_id, sealed = google.box.seal(brand_id, grant.refresh_token)
    with connection.transaction():
        connection.execute("select 1 from brands where id = %s for update", (brand_id,))
        connection.execute(
            "insert into google_tokens (brand_id, ciphertext, key_id, scopes) "
            "values (%s, %s, %s, %s) on conflict (brand_id) do update set "
            "ciphertext = excluded.ciphertext, key_id = excluded.key_id, scopes = excluded.scopes",
            (brand_id, sealed, key_id, sorted(grant.scopes)),
        )
        connection.execute(
            "delete from google_connections where brand_id = %s and not provider = any(%s)",
            (brand_id, products),
        )
        # Another Google account may not reach the chosen property: choose again, and never mix
        # the two accounts' data.
        switched = connection.execute(
            "update google_connections set property = null, property_name = null, "
            "imported_through = null, status = 'choose_property' where brand_id = %s "
            "and google_email is distinct from %s returning provider",
            (brand_id, grant.email),
        ).fetchall()
        for (product,) in switched:
            clear_product(connection, brand_id, product)
        for product in products:
            connection.execute(
                "insert into google_connections (brand_id, provider, google_email) "
                "values (%s, %s, %s) on conflict (brand_id, provider) do update set "
                "google_email = excluded.google_email, error_code = null, connected_at = now(), "
                "status = case when google_connections.property is null "
                "  then 'choose_property' else 'active' end",
                (brand_id, product, grant.email),
            )
    return products


def mark_reconnect(connection: Connection, brand_id: UUID, code: str) -> None:
    """History stays (FR-8.9). The token is kept: it is replaced at the next consent."""
    connection.execute(
        "update google_connections set status = case when property is null "
        "  then 'choose_property' else 'reconnect' end, error_code = %s where brand_id = %s",
        (code, brand_id),
    )


def access(connection: Connection, google: Google, brand_id: UUID) -> tuple[str, frozenset[str]]:
    """A fresh access token for the brand, kept in memory only, and its scopes.

    NotConnectedError, ReconnectError (after marking the connections), or GoogleError."""
    row = connection.execute(
        "select key_id, ciphertext from google_tokens where brand_id = %s", (brand_id,)
    ).fetchone()
    if row is None:
        raise NotConnectedError
    key_id, sealed = row
    try:
        refresh_token = google.box.open(brand_id, key_id, bytes(sealed))
    except TokenUnreadableError:
        log.error("google_token_unreadable", brand_id=str(brand_id), key_id=key_id)
        mark_reconnect(connection, brand_id, "google_token_unreadable")
        raise ReconnectError from None
    try:
        token, scopes = google.oauth.refresh(refresh_token)
    except ConsentRevokedError:
        mark_reconnect(connection, brand_id, "google_consent_revoked")
        raise ReconnectError from None
    if not google.box.is_current(key_id):  # Rotation: re-encrypt with the newest key.
        new_key, resealed = google.box.seal(brand_id, refresh_token)
        connection.execute(
            "update google_tokens set key_id = %s, ciphertext = %s where brand_id = %s",
            (new_key, resealed, brand_id),
        )
    return token, scopes


def forget(
    connection: Connection, google: Google | None, brand_id: UUID, *, delete_data: bool
) -> bool:
    """Disconnect (BR-37): deletes the token and the connections, and the imported data if asked.

    Returns True when Google was told to end the consent. It is not told while another brand uses
    the same Google account: Google ends every token of that account for Kyro at once."""
    with connection.transaction():
        row = connection.execute(
            "delete from google_tokens where brand_id = %s returning key_id, ciphertext",
            (brand_id,),
        ).fetchone()
        # A Google window opened before disconnecting must not connect the brand again.
        connection.execute("delete from oauth_states where brand_id = %s", (brand_id,))
        emails = connection.execute(
            "delete from google_connections where brand_id = %s returning google_email",
            (brand_id,),
        ).fetchall()
        if delete_data:
            for tables in METRIC_TABLES.values():
                for table in tables:
                    connection.execute(
                        psycopg.sql.SQL("delete from {} where brand_id = %s").format(
                            psycopg.sql.Identifier(table)
                        ),
                        (brand_id,),
                    )
    email = next((found for (found,) in emails if found), None)
    if row is not None and email is None:
        log.warning("google_not_revoked_no_email", brand_id=str(brand_id))
    if row is None or google is None or email is None:
        return False
    shared = connection.execute(
        "select 1 from google_connections where google_email = %s limit 1", (email,)
    ).fetchone()
    if shared is not None:
        return False
    try:
        refresh_token = google.box.open(brand_id, row[0], bytes(row[1]))
    except TokenUnreadableError:
        return False
    return google.oauth.revoke(refresh_token)


def clear_product(connection: Connection, brand_id: UUID, product: str) -> None:
    """Imported data of another property must never be mixed with the new one's."""
    for table in METRIC_TABLES[product]:
        connection.execute(
            psycopg.sql.SQL("delete from {} where brand_id = %s").format(
                psycopg.sql.Identifier(table)
            ),
            (brand_id,),
        )
