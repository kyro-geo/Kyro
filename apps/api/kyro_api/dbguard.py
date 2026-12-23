"""Refuse to let tools, tests and scripts reach a database that is not on this computer.

A developer's `.env` may hold the address of a hosted database. Tests, the migration check and the
operator scripts read settings from `.env`, so without this guard one command could change real
data. Every such tool calls `require_local_database` before it connects.

A remote database is allowed only when the environment variable `ALLOW_REMOTE_DATABASE_HOST` names
that exact host. It is read from the process environment only, never from `.env`, so it must be
typed on purpose for one command. Anything the guard cannot read is refused.
"""

import ipaddress
import os

import psycopg

OPT_IN = "ALLOW_REMOTE_DATABASE_HOST"
LOCAL_NAMES = frozenset({"localhost"})
# Connection settings that can send libpq somewhere other than `host` (or read a file that does).
REDIRECTING_KEYS = ("service", "servicefile", "passfile")
# The same, set in the environment, where libpq reads them when the address leaves them out.
REDIRECTING_VARIABLES = ("PGSERVICE", "PGSERVICEFILE", "PGHOSTADDR")


class RemoteDatabaseError(RuntimeError):
    """The database address is not local, or cannot be read, and no opt-in names it."""


def _is_local(host: str) -> bool:
    if host.lower() in LOCAL_NAMES:
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def database_hosts(url: str) -> list[str]:
    """Every host and host address that `url` could connect to.

    A URI inside `dbname` is not read: psycopg passes the conninfo to `PQconnectStart`, which
    never expands it. Recheck this if connections ever use `expand_dbname`.
    """
    try:
        params = psycopg.conninfo.conninfo_to_dict(url)
    except psycopg.Error as error:
        raise RemoteDatabaseError("the database address cannot be read") from error
    for key in REDIRECTING_KEYS:
        if params.get(key):
            raise RemoteDatabaseError(f"the database address uses '{key}', which is not checked")
    for variable in REDIRECTING_VARIABLES:
        if os.environ.get(variable) and not (variable == "PGHOSTADDR" and params.get("hostaddr")):
            raise RemoteDatabaseError(f"{variable} is set, which the guard does not check")
    hosts = [h for h in str(params.get("host") or "").split(",") if h]
    addresses = [a for a in str(params.get("hostaddr") or "").split(",") if a]
    if not hosts and not addresses:
        # libpq would fall back to PGHOST or a default socket: never guess.
        raise RemoteDatabaseError("the database address names no host")
    if any(h.startswith("/") or h.startswith("@") for h in hosts):
        raise RemoteDatabaseError("the database address uses a socket path, which is not checked")
    return hosts + addresses


def require_local_database(url: str, *, purpose: str, opt_in: bool = True) -> None:
    """Raise `RemoteDatabaseError` unless every host in `url` is local or explicitly allowed.

    `opt_in=False` ignores `ALLOW_REMOTE_DATABASE_HOST`: for the database tests, which write
    test rows and must never run anywhere but a throwaway local database.
    """
    allowed = os.environ.get(OPT_IN, "").strip().lower() if opt_in else ""
    remote = [h for h in database_hosts(url) if not _is_local(h)]
    if not remote:
        return
    if allowed and all(h.lower() == allowed for h in remote):
        return
    hint = (
        f" To allow one remote host for this command only, set {OPT_IN} to that exact host name."
        if opt_in
        else ""
    )
    raise RemoteDatabaseError(
        f"refusing to run {purpose} against a database that is not local.{hint}"
    )
