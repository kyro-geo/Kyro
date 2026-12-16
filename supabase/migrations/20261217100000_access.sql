-- Who may reach the data (D-023).
--   kyro_user      The API runs each customer request as this role. Row Level Security limits it
--                  to the rows of the signed-in user.
--   service_role   Trusted server jobs. It bypasses Row Level Security.
--   anon, authenticated   Supabase's public Data API. They get nothing: a customer who called it
--                  directly would bypass plan limits (BR-46).

-- Before the privilege changes below, so that its functions stay callable.
create extension if not exists vector with schema extensions;

do $$
begin
  -- Roles belong to the server, not to one database.
  if not exists (select from pg_roles where rolname = 'kyro_user') then
    create role kyro_user nologin noinherit;
  end if;
end
$$;
grant kyro_user to postgres;

grant usage on schema public to kyro_user;
grant usage on schema extensions to kyro_user;

-- Supabase gives its public roles every privilege on new objects. Take that away.
revoke all on all tables in schema public from anon, authenticated;
revoke all on all sequences in schema public from anon, authenticated;
revoke all on all functions in schema public from public, anon, authenticated;
alter default privileges for role postgres in schema public
  revoke all on tables from anon, authenticated;
alter default privileges for role postgres in schema public
  revoke all on sequences from anon, authenticated;
alter default privileges for role postgres in schema public
  revoke execute on functions from anon, authenticated;
-- Stated here because newer Supabase projects may not grant it by default.
grant usage on schema public to service_role;
alter default privileges for role postgres in schema public
  grant select, insert, update, delete on tables to service_role;
alter default privileges for role postgres in schema public
  grant usage, select on sequences to service_role;
-- Every function grant is explicit from here on, in all schemas.
alter default privileges for role postgres revoke execute on functions from public;

-- Helpers that no API role can call. Triggers still run them.
create schema private;

create function private.set_updated_at() returns trigger
language plpgsql set search_path = ''
as $$
begin
  new.updated_at := now();
  return new;
end
$$;

-- Gives a table with a brand_id column the standard policy: the brand must be the user's own.
create procedure private.protect_brand_table(target regclass, writes text default '')
language plpgsql set search_path = ''
as $$
begin
  execute format('alter table %s enable row level security', target);
  execute format(
    'create policy own_brand on %s to kyro_user
       using (brand_id in (select id from public.brands where user_id = (select auth.uid())))
       with check (brand_id in (select id from public.brands where user_id = (select auth.uid())))',
    target);
  execute format('grant select %s on %s to kyro_user', writes, target);
end
$$;
