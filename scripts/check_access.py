"""Find tables and functions that the wrong role could reach (D-023, NFR-8).

Used by check_migrations.py after it has applied every migration.
"""

from typing import Any

import psycopg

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
