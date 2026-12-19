"""Connecting GA4 and Search Console, read-only (FR-8.9, FR-10.17, UC-30, API-35, BR-37, D-052).

1. POST /api/brands/{id}/google/connect gives Google's consent URL with a single-use state.
2. Google sends the customer back to the web app, which posts the code and state to
   POST /api/google/callback with the customer's own session: the state must be theirs.
3. GET .../google/properties lists what the consent reaches; PUT .../google/{product} chooses.
4. DELETE .../google disconnects, and deletes the imported data when asked.
"""

import hashlib
import secrets
from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query
from psycopg.rows import dict_row
from pydantic import BaseModel, Field

from kyro_api import jobs
from kyro_api.auth import CurrentUser
from kyro_api.brands import OwnBrand, Queue, limits
from kyro_api.db import Database, user_transaction
from kyro_api.errors import problem, responses
from kyro_api.google import store
from kyro_api.google.data import Property
from kyro_api.google.oauth import ConsentRevokedError, GoogleError
from kyro_api.google.store import Google, NotConnectedError, ReconnectError
from kyro_api.settings import Settings, get_settings

router = APIRouter(tags=["google"])
FEATURE = "google_data"
OPEN_STATES = 5  # Unfinished consents a brand may have at once, each for ten minutes.
Product = Literal["ga4", "gsc"]


def get_google(settings: Annotated[Settings, Depends(get_settings)]) -> Google | None:
    return store.google_for(settings)


GoogleServices = Annotated[Google | None, Depends(get_google)]


class GoogleConnection(BaseModel):
    provider: Product
    status: Literal["choose_property", "active", "reconnect"]
    google_email: str | None
    property: str | None
    property_name: str | None
    error_code: str | None
    connected_at: datetime
    imported_through: date | None  # "Data as of".
    last_import_at: datetime | None


class GoogleStatus(BaseModel):
    available: bool  # False until the team has set up Google (Q-015).
    allowed: bool  # False on plans without Google data (Free).
    connections: list[GoogleConnection]


class ConsentUrl(BaseModel):
    url: str


class CallbackBody(BaseModel):
    state: str = Field(min_length=20, max_length=200)
    code: str | None = Field(default=None, min_length=1, max_length=2000)
    error: str | None = Field(default=None, max_length=200)  # Google's, e.g. "access_denied".


class Connected(BaseModel):
    brand_id: UUID
    products: list[Product]


class GoogleProperty(BaseModel):
    id: str
    name: str
    account: str | None


class GoogleChoices(BaseModel):
    """Null for a product the customer did not give access to."""

    ga4: list[GoogleProperty] | None
    gsc: list[GoogleProperty] | None


class PropertyChoice(BaseModel):
    property: str = Field(min_length=1, max_length=500)


class Disconnected(BaseModel):
    revoked_at_google: bool


def _hash(state: str) -> bytes:
    return hashlib.sha256(state.encode()).digest()


def _require(google: Google | None) -> Google:
    if google is None:
        raise problem(503, "google_unavailable", "Google connections are not switched on yet.")
    return google


def _access(connection: Database, google: Google, brand_id: UUID) -> tuple[str, frozenset[str]]:
    try:
        return store.access(connection, google, brand_id)
    except NotConnectedError:
        raise problem(409, "google_not_connected", "Connect Google first.") from None
    except ReconnectError:
        raise problem(409, "google_reconnect", "Google access has ended. Reconnect.") from None
    except GoogleError as error:
        raise problem(502, error.code, "Google did not answer. Try again in a minute.") from None


def _connections(connection: Database, user: UUID, brand_id: UUID) -> list[GoogleConnection]:
    with user_transaction(connection, user), connection.cursor(row_factory=dict_row) as cursor:
        rows = cursor.execute(
            "select provider, status, google_email, property, property_name, error_code, "
            "connected_at, imported_through, last_import_at from google_connections "
            "where brand_id = %s order by provider",
            (brand_id,),
        ).fetchall()
    return [GoogleConnection.model_validate(row) for row in rows]


@router.get(
    "/api/brands/{brand_id}/google",
    operation_id="getGoogleStatus",
    responses=responses(401, 403, 404),
)
def get_status(
    brand: OwnBrand, user: CurrentUser, connection: Database, google: GoogleServices
) -> GoogleStatus:
    return GoogleStatus(
        available=google is not None,
        allowed=limits(connection, user).allows(FEATURE),
        connections=_connections(connection, user, brand.id),
    )


@router.post(
    "/api/brands/{brand_id}/google/connect",
    operation_id="startGoogleConsent",
    responses=responses(401, 402, 403, 404, 429, 503),
)
def start_consent(
    brand: OwnBrand, user: CurrentUser, connection: Database, google: GoogleServices
) -> ConsentUrl:
    limits(connection, user).require(FEATURE)
    found = _require(google)
    state = secrets.token_urlsafe(32)
    with connection.transaction():
        connection.execute("select 1 from brands where id = %s for update", (brand.id,))
        connection.execute("delete from oauth_states where expires_at < now() - interval '1 day'")
        row = connection.execute(
            "select count(*) from oauth_states where brand_id = %s and used_at is null "
            "and expires_at > now()",
            (brand.id,),
        ).fetchone()
        if row and row[0] >= OPEN_STATES:
            raise problem(429, "too_many_attempts", "Finish the Google window you opened first.")
        connection.execute(
            "insert into oauth_states (state_hash, user_id, brand_id) values (%s, %s, %s)",
            (_hash(state), user, brand.id),
        )
    return ConsentUrl(url=found.oauth.authorize_url(state))


@router.post(
    "/api/google/callback",
    operation_id="finishGoogleConsent",
    responses=responses(400, 401, 402, 403, 404, 409, 502, 503),
)
def finish_consent(
    body: CallbackBody, user: CurrentUser, connection: Database, google: GoogleServices
) -> Connected:
    # Used up first, so a replayed or raced callback finds nothing (CSRF, D-052).
    row = connection.execute(
        "update oauth_states set used_at = now() where state_hash = %s and user_id = %s "
        "and provider = 'google' and used_at is null and expires_at > now() returning brand_id",
        (_hash(body.state), user),
    ).fetchone()
    if row is None:
        raise problem(400, "google_state_invalid", "This Google window has expired. Connect again.")
    brand_id: UUID = row[0]
    with user_transaction(connection, user):
        own = connection.execute(
            "select 1 from brands where id = %s and archived_at is null", (brand_id,)
        ).fetchone()
    if own is None:
        raise problem(404, "brand_not_found", "We can't find this brand.")
    if body.error or not body.code:
        raise problem(409, "google_consent_denied", "Google access was not given.")
    limits(connection, user).require(FEATURE)
    found = _require(google)
    try:
        grant = found.oauth.exchange(body.code)
    except ConsentRevokedError:  # The code expired or was already used.
        raise problem(400, "google_state_invalid", "This Google window has expired.") from None
    except GoogleError as error:
        raise problem(502, error.code, "Google did not answer. Try again in a minute.") from None
    if not store.products_of(grant.scopes):
        # Not revoked: that would also end other brands' consents of the same Google account.
        raise problem(
            409, "google_no_access", "Tick Analytics or Search Console in the Google window."
        )
    products = store.save_grant(connection, found, brand_id, grant)
    return Connected(brand_id=brand_id, products=products)


def _choices(
    google: Google, token: str, scopes: frozenset[str], product: str
) -> list[Property] | None:
    if product not in store.products_of(scopes):
        return None
    try:
        if product == "ga4":
            return google.data.ga4_properties(token)
        return google.data.gsc_sites(token)
    except GoogleError as error:
        raise problem(502, error.code, "Google did not answer. Try again in a minute.") from None


@router.get(
    "/api/brands/{brand_id}/google/properties",
    operation_id="listGoogleProperties",
    responses=responses(401, 402, 403, 404, 409, 502, 503),
)
def list_properties(
    brand: OwnBrand, user: CurrentUser, connection: Database, google: GoogleServices
) -> GoogleChoices:
    limits(connection, user).require(FEATURE)
    found = _require(google)
    token, scopes = _access(connection, found, brand.id)

    def out(product: str) -> list[GoogleProperty] | None:
        listed = _choices(found, token, scopes, product)
        if listed is None:
            return None
        return [GoogleProperty(id=p.id, name=p.name, account=p.account) for p in listed]

    return GoogleChoices(ga4=out("ga4"), gsc=out("gsc"))


@router.put(
    "/api/brands/{brand_id}/google/{product}",
    operation_id="chooseGoogleProperty",
    responses=responses(401, 402, 403, 404, 409, 502, 503),
)
def choose_property(
    body: PropertyChoice,
    brand: OwnBrand,
    user: CurrentUser,
    connection: Database,
    google: GoogleServices,
    queue: Queue,
    product: Annotated[Product, Path()],
) -> GoogleConnection:
    limits(connection, user).require(FEATURE)
    found = _require(google)
    token, scopes = _access(connection, found, brand.id)
    listed = _choices(found, token, scopes, product)
    if listed is None:
        raise problem(409, "google_not_connected", "Connect Google first.")
    chosen = next((p for p in listed if p.id == body.property), None)
    if chosen is None:
        raise problem(409, "google_property_unknown", "This Google account can't read it.")
    with connection.transaction():
        current = connection.execute(
            "select property from google_connections where brand_id = %s and provider = %s "
            "for update",
            (brand.id, product),
        ).fetchone()
        if current is None:
            raise problem(409, "google_not_connected", "Connect Google first.")
        changed = current[0] != chosen.id
        if changed:
            store.clear_product(connection, brand.id, product)
        connection.execute(
            "update google_connections set property = %s, property_name = %s, status = 'active', "
            "error_code = null, imported_through = case when %s then null "
            "else imported_through end where brand_id = %s and provider = %s",
            (chosen.id, chosen.name, changed, brand.id, product),
        )
    try:
        queue(jobs.IMPORT_GOOGLE, str(brand.id))
    except jobs.QueueUnavailableError:
        pass  # The hourly planner imports it instead.
    return next(c for c in _connections(connection, user, brand.id) if c.provider == product)


@router.delete(
    "/api/brands/{brand_id}/google",
    operation_id="disconnectGoogle",
    responses=responses(401, 403, 404),
)
def disconnect(
    user: CurrentUser,
    connection: Database,
    google: GoogleServices,
    brand_id: Annotated[UUID, Path()],
    delete_data: Annotated[bool, Query()] = False,
) -> Disconnected:
    """Allowed on every plan and for archived brands, so a customer who moved to a smaller plan
    can still take Kyro's access away."""
    with user_transaction(connection, user):
        own = connection.execute("select 1 from brands where id = %s", (brand_id,)).fetchone()
    if own is None:
        raise problem(404, "brand_not_found", "We can't find this brand.")
    revoked = store.forget(connection, google, brand_id, delete_data=delete_data)
    return Disconnected(revoked_at_google=revoked)
