-- The sign-in service (GoTrue v2.199.0) creates these tables when it starts. The test database has
-- no sign-in service, so the tests create the columns Kyro reads, with the same names and types.
-- Checked against a running GoTrue on 17 Dec 2026. Never used outside the tests.
create table if not exists auth.sessions (
  id uuid primary key,
  user_id uuid not null references auth.users (id) on delete cascade,
  created_at timestamptz default now(),
  updated_at timestamptz default now(),
  not_after timestamptz,
  refreshed_at timestamp,
  user_agent text,
  ip inet
);
create table if not exists auth.identities (
  id uuid primary key default gen_random_uuid(),
  provider_id text not null,
  user_id uuid not null references auth.users (id) on delete cascade,
  identity_data jsonb not null,
  provider text not null,
  last_sign_in_at timestamptz,
  created_at timestamptz default now(),
  updated_at timestamptz default now(),
  email text generated always as (lower(identity_data ->> 'email')) stored,
  unique (provider_id, provider)
);
create index if not exists sessions_user_id_idx on auth.sessions (user_id);
grant all on auth.sessions, auth.identities to postgres;
