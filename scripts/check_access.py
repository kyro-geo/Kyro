"""Find tables and functions that the wrong role could reach (D-023, NFR-8).

Used by check_migrations.py after it has applied every migration.
"""

from typing import Any

import psycopg

# Tables that no customer request may read, with the reason. Any other table needs a policy,
# so a new table without one fails the check.
BACKEND_ONLY: dict[str, str] = {}

TABLES = """
select c.relname,
       c.relrowsecurity,
       exists (select from pg_policy p where p.polrelid = c.oid
               and 'kyro_user'::regrole = any (p.polroles)),
       exists (select from pg_policy p where p.polrelid = c.oid
               and p.polroles <> array['kyro_user'::regrole::oid]),
       has_any_column_privilege('kyro_user', c.oid, 'select, insert, update')
         or has_table_privilege('kyro_user', c.oid, 'delete, truncate')
from pg_class c
where c.relnamespace = 'public'::regnamespace and c.relkind in ('r', 'p')
order by 1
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
    problems = []
    tables = connection.execute(TABLES).fetchall()
    for name, secured, has_policy, other_policy, reachable in tables:
        if not secured:
            problems.append(f"{name}: Row Level Security is off")
        if other_policy:
            problems.append(f"{name}: has a policy for a role other than kyro_user")
        if name in BACKEND_ONLY:
            if has_policy or reachable:
                problems.append(f"{name}: is listed as backend only, but kyro_user can reach it")
        elif not has_policy:
            problems.append(f"{name}: has no policy; add one, or list it in BACKEND_ONLY")
    missing = BACKEND_ONLY.keys() - {row[0] for row in tables}
    problems += [f"{name}: is in BACKEND_ONLY but does not exist" for name in sorted(missing)]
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
