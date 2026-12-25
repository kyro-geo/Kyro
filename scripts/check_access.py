"""Find tables and functions that the wrong role could reach (D-023, NFR-8).

Used by check_migrations.py after it has applied every migration. Run on its own, it checks the
database in DATABASE_URL in a read-only session, and also says how many migrations it has:

    uv run python scripts/check_access.py

It refuses a database that is not on this computer unless ALLOW_REMOTE_DATABASE_HOST names its
host for this one command (kyro_api/dbguard.py), for example to check the main database
before the first owner signs up. It never writes: every statement runs in a
read-only transaction, rolled back.
Exit status: 0 when there is no problem, 1 when there are problems, 2 when it refuses to run.
"""

import argparse
import sys
from typing import Any

import psycopg
from kyro_api.dbguard import RemoteDatabaseError, require_local_database
from kyro_api.settings import get_settings
from migrate import MIGRATIONS, applied_versions
from pydantic import ValidationError

CONNECT_TIMEOUT_SECONDS = 10
STATEMENT_TIMEOUT = "30s"

# Tables that no customer request may read, with the reason. Any other table needs a policy,
# so a new table without one fails the check.
BACKEND_ONLY: dict[str, str] = {
    "webhook_events": "payment and GitHub events, with personal data until processed",
    "llm_calls": "Kyro's own costs",
    "spend_counters": "Kyro's own costs",
    "ops_alerts": "team only",
    "admin_roles": "team only",
    "audit_log": "team only",
    "feature_flags": "read by the server, which applies them",
    "entitlement_overrides": "read by the entitlement service",
    "email_log": "delivery records for the team",
    "payment_orders": "Safepay orders, read through the billing API (D-075)",
    "one_time_claims": "would show who used a trial or a free scan",
    "google_tokens": "encrypted Google refresh tokens (D-052)",
    "oauth_states": "single-use OAuth states, checked by the server (D-052)",
}

# Tables that are the same for every customer and hold no customer data.
SHARED = {"plans", "add_ons", "prices", "credit_costs", "engines", "model_markers"}

# The only conditions a policy may use. Anything else is a mistake until it is added here.
OWN_BRAND = (
    "(brand_id IN ( SELECT brands.id FROM public.brands "
    "WHERE (brands.user_id = ( SELECT auth.uid() AS uid))))"
)
OWN_ROWS = {
    "(id = ( SELECT auth.uid() AS uid))",  # profiles
    "(user_id = ( SELECT auth.uid() AS uid))",
    OWN_BRAND,
}
# Exceptions by table.
OTHER_CONDITIONS = {
    # Row Level Security on probe_runs limits the inner query to the user's own runs.
    "shared_answers": {
        "(EXISTS ( SELECT FROM public.probe_runs r WHERE (r.shared_answer_id = shared_answers.id)))"
    },
    "support_tickets": {
        f"((user_id = ( SELECT auth.uid() AS uid)) AND ((brand_id IS NULL) OR {OWN_BRAND}))"
    },
    "ticket_messages": {"((user_id = ( SELECT auth.uid() AS uid)) AND (author = 'user'::text))"},
}

# Made by Supabase. A new schema of ours must be added to this check first.
KNOWN_SCHEMAS = (
    "auth cron extensions graphql graphql_public net pgbouncer pgmq private public realtime "
    "storage supabase_functions supabase_migrations vault"
).split()

TABLES = """
select c.relname,
       c.relrowsecurity,
       exists (select from pg_policy p where p.polrelid = c.oid
               and p.polpermissive and 'kyro_user'::regrole = any (p.polroles)),
       exists (select from pg_policy p where p.polrelid = c.oid
               and p.polroles <> array['kyro_user'::regrole::oid]),
       has_any_column_privilege('kyro_user', c.oid, 'select, insert, update')
         or has_table_privilege('kyro_user', c.oid, 'delete'),
       has_table_privilege('kyro_user', c.oid, 'truncate, trigger, references')
from pg_class c
where c.relnamespace = 'public'::regnamespace and c.relkind in ('r', 'p')
order by 1
"""

POLICIES = """
select c.relname, p.polcmd, p.polname,
       -- A restrictive policy can only take access away.
       array_remove(array[pg_get_expr(p.polqual, c.oid), pg_get_expr(p.polwithcheck, c.oid)], null)
from pg_policy p join pg_class c on c.oid = p.polrelid
where c.relnamespace = 'public'::regnamespace and p.polpermissive
order by 1, 3
"""

SCHEMAS = """
select n.nspname, r.rolname
from pg_namespace n
left join pg_roles r on r.rolname in ('anon', 'authenticated', 'kyro_user')
  and has_schema_privilege(r.oid, n.oid, 'usage')
where n.nspname !~ '^pg_' and n.nspname <> 'information_schema'
  and (n.nspname <> all (%s) or n.nspname = 'private' and r.rolname is not null)
order by 1, 2
"""

# Supabase's public Data API uses these roles, and would skip the plan limits.
PUBLIC_ACCESS = """
select r.rolname, c.relname
from pg_class c, pg_roles r
where c.relnamespace = 'public'::regnamespace and c.relkind in ('r', 'p', 'v', 'm', 'f')
  and r.rolname in ('anon', 'authenticated')
  and (has_any_column_privilege(r.oid, c.oid, 'select, insert, update')
       or has_table_privilege(r.oid, c.oid, 'delete, truncate'))
order by 1, 2
"""

VIEWS = """
select relname from pg_class
where relnamespace = 'public'::regnamespace
  and (relkind in ('m', 'f')
       or relkind = 'v' and not coalesce(reloptions, '{}') && array['security_invoker=true'])
order by 1
"""

FUNCTIONS = """
select p.oid::regprocedure::text,
       r.rolname,
       p.prosecdef and not exists (
         select from unnest(p.proconfig) s where s in ('search_path=', 'search_path=""'))
from pg_proc p
left join pg_roles r on r.rolname in ('anon', 'authenticated', 'kyro_user')
  and has_function_privilege(r.oid, p.oid, 'execute')
where p.pronamespace in ('public'::regnamespace, 'private'::regnamespace)
order by 1, 2
"""


# The API reads the sign-in service's tables with the role of DATABASE_URL. Without the right every
# request fails; with rows hidden by Row Level Security, two-factor sign-in would look switched off.
SIGN_IN = """
select t.name, c.oid is not null,
       has_table_privilege(c.oid, 'select') and has_table_privilege(c.oid, t.change),
       c.relrowsecurity and not (r.rolbypassrls or r.rolsuper)
from (values ('sessions', 'delete'), ('mfa_factors', 'delete'), ('users', 'update'))
     t (name, change)
join pg_roles r on r.rolname = current_user
left join pg_class c on c.relnamespace = 'auth'::regnamespace and c.relname = t.name
"""


def access_problems(connection: psycopg.Connection[Any]) -> list[str]:
    connection.execute("select set_config('search_path', '', true)")
    problems = []
    for name, role in connection.execute(SCHEMAS, (KNOWN_SCHEMAS,)):
        access = f"{role} can use it" if name == "private" else "this check does not cover it"
        problems.append(f"schema {name}: {access}")
    tables = connection.execute(TABLES).fetchall()
    for name, secured, has_policy, other_policy, reachable, beyond_rls in tables:
        if not secured:
            problems.append(f"{name}: Row Level Security is off")
        if other_policy:
            problems.append(f"{name}: has a policy for a role other than kyro_user")
        if beyond_rls:
            problems.append(f"{name}: kyro_user may truncate it, which ignores the policies")
        if name in BACKEND_ONLY:
            if has_policy or reachable:
                problems.append(f"{name}: is listed as backend only, but kyro_user can reach it")
        elif not has_policy:
            problems.append(f"{name}: has no policy; add one, or list it in BACKEND_ONLY")
    missing = BACKEND_ONLY.keys() - {row[0] for row in tables}
    problems += [f"{name}: is in BACKEND_ONLY but does not exist" for name in sorted(missing)]
    for name, command, policy, conditions in connection.execute(POLICIES):
        allowed = OWN_ROWS | OTHER_CONDITIONS.get(name, set())
        if name in SHARED and command == "r":
            allowed = {"true"}
        for condition in conditions:
            if " ".join(condition.split()) not in allowed:
                problems.append(f"{name}: policy {policy} has an unknown condition: {condition}")
    for role, name in connection.execute(PUBLIC_ACCESS):
        problems.append(f"{name}: {role} has access")
    for (name,) in connection.execute(VIEWS):
        problems.append(f"{name}: a view must use security_invoker, or it ignores the policies")
    for signature, role, unsafe in connection.execute(FUNCTIONS):
        if role:
            problems.append(f"{signature}: {role} can call it")
        if unsafe:
            problems.append(f"{signature}: SECURITY DEFINER needs an empty search_path")
    return problems


def sign_in_problems(connection: psycopg.Connection[Any]) -> list[str]:
    """Only for a database that has the sign-in service, so not part of the migration check."""
    problems = []
    for name, exists, allowed, hidden in connection.execute(SIGN_IN):
        if not exists:
            problems.append(f"auth.{name}: does not exist, so the API refuses every request")
        elif not allowed:
            problems.append(f"auth.{name}: the server's role cannot use it")
        elif hidden:
            problems.append(f"auth.{name}: Row Level Security hides rows from the server's role")
    return problems


class NotReadOnlyError(RuntimeError):
    """The session would accept writes, so the check does not run."""


def connect_read_only(url: str) -> psycopg.Connection[Any]:
    """A connection whose every transaction is read-only: `BEGIN READ ONLY`, which also works
    through a connection pooler that ignores startup options."""
    connection = psycopg.connect(url, connect_timeout=CONNECT_TIMEOUT_SECONDS)
    connection.read_only = True
    return connection


def migration_lines(connection: psycopg.Connection[Any]) -> tuple[list[str], list[str]]:
    """What the database has of supabase/migrations: lines to show, and problems."""
    files = sorted(file.name[:14] for file in MIGRATIONS.glob("*.sql"))
    applied = applied_versions(connection)
    if not applied:
        return [f"0 of {len(files)} migrations applied (no migration history)"], [
            "the database has no migration history: apply them with scripts/migrate.py"
        ]
    lines = [f"{len(applied & set(files))} of {len(files)} migrations applied"]
    problems = [
        f"the database has a version without a file: {v}" for v in sorted(applied - set(files))
    ]
    pending = [v for v in files if v not in applied]
    if pending:
        lines.append(f"not applied: {', '.join(pending)}")
        problems.append(
            f"{len(pending)} migration{'s are' if len(pending) > 1 else ' is'} not applied"
        )
    return lines, problems


def check(connection: psycopg.Connection[Any]) -> tuple[list[str], list[str]]:
    """Run every read in one read-only transaction and roll it back."""
    try:
        (state,) = connection.execute("show transaction_read_only").fetchone() or ("off",)
        if state != "on":
            raise NotReadOnlyError("the session is not read-only, so nothing was checked")
        connection.execute("select set_config('statement_timeout', %s, true)", (STATEMENT_TIMEOUT,))
        lines, problems = migration_lines(connection)
        problems += access_problems(connection)
        problems += sign_in_problems(connection)
    finally:
        connection.rollback()
    return lines, problems


def main(argv: list[str] | None = None) -> int:
    argparse.ArgumentParser(description=__doc__).parse_args(argv)
    try:
        # The settings refuse a remote address with ENVIRONMENT=local first (D-105).
        url = get_settings().database_url.get_secret_value()
        require_local_database(url, purpose="the access check")
    except (RemoteDatabaseError, ValidationError) as error:
        print(error, file=sys.stderr)
        return 2
    try:
        with connect_read_only(url) as connection:
            lines, problems = check(connection)
    except NotReadOnlyError as error:
        print(error, file=sys.stderr)
        return 2
    except psycopg.Error as error:
        # The message of a failed connection or query; psycopg never puts the password in it.
        print(
            f"the access check could not finish: {type(error).__name__}: {error}", file=sys.stderr
        )
        return 2
    print("\n".join(lines))
    print("\n".join(f"- {p}" for p in problems) if problems else "access check: no problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
