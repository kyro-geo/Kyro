"""Give a team member a role in the admin console, or take it away (D-038).

Usage:
    uv run python scripts/grant_admin.py EMAIL viewer|operator|owner
    uv run python scripts/grant_admin.py EMAIL --remove

The person must have a Kyro account already. Runs against DATABASE_URL with the server's rights,
because the console cannot grant its own first role. The change is written to the audit log with
no actor, as done by the system. A database that is not local needs ALLOW_REMOTE_DATABASE_HOST
set to its host for this one command (kyro_api/dbguard.py).
"""

import argparse
import sys

import psycopg
from kyro_api.dbguard import RemoteDatabaseError, require_local_database
from kyro_api.settings import get_settings
from pydantic import ValidationError

ROLES = ("viewer", "operator", "owner")


def grant(url: str, email: str, role: str | None) -> str:
    with psycopg.connect(url) as connection, connection.transaction():
        row = connection.execute(
            "select id from auth.users where lower(email) = lower(%s)", (email,)
        ).fetchone()
        if row is None:
            raise SystemExit("No account with this email. Sign up first.")
        user = row[0]
        if role is None:
            removed = connection.execute(
                "delete from admin_roles where user_id = %s returning role", (user,)
            ).fetchone()
            if removed is None:
                return f"no role to remove for {user}"
        else:
            connection.execute(
                "insert into admin_roles (user_id, role) values (%s, %s)"
                " on conflict (user_id) do update set role = excluded.role",
                (user, role),
            )
        # IDs only: the audit log never holds personal data.
        connection.execute(
            "insert into audit_log (actor_id, action, target_type, target_id, detail)"
            " values (null, 'admin_role.set', 'user', %s, jsonb_build_object('role', %s::text))",
            (str(user), role),
        )
    return f"{role or 'no role'} for {user}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("email")
    parser.add_argument("role", nargs="?", choices=ROLES)
    parser.add_argument("--remove", action="store_true")
    args = parser.parse_args()
    if bool(args.role) == args.remove:
        parser.error("give a role, or --remove")
    try:
        url = get_settings().database_url.get_secret_value()
        require_local_database(url, purpose="grant_admin")
    except (RemoteDatabaseError, ValidationError) as error:
        raise SystemExit(str(error)) from error
    print(grant(url, args.email, args.role))


if __name__ == "__main__":
    sys.exit(main())
