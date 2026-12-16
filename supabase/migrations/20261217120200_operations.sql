-- Running the service: team access, audit, flags, overrides, email and support.

create table public.admin_roles (
  user_id uuid primary key references public.profiles (id) on delete cascade,
  role text not null check (role in ('viewer', 'operator', 'owner')),
  granted_by uuid references public.profiles (id) on delete set null,
  created_at timestamptz not null default now()
);
create index on public.admin_roles (granted_by);

-- IDs only, without foreign keys: the record must outlive what it describes.
create table public.audit_log (
  id bigint generated always as identity primary key,
  actor_id uuid,
  action text not null,
  target_type text not null,
  target_id text,
  detail jsonb not null default '{}',
  correlation_id text,
  created_at timestamptz not null default now()
);
comment on column public.audit_log.actor_id is 'Null when the system acted.';
comment on column public.audit_log.detail is 'Never personal data.';
create index on public.audit_log (created_at);
create index on public.audit_log (target_type, target_id);

create function private.refuse_audit_change() returns trigger
language plpgsql set search_path = ''
as $$
begin
  raise exception 'the audit log cannot be changed' using errcode = 'restrict_violation';
end
$$;
create trigger append_only before update or delete on public.audit_log
  for each row execute function private.refuse_audit_change();
create trigger no_truncate before truncate on public.audit_log
  for each statement execute function private.refuse_audit_change();

create table public.feature_flags (
  key text primary key check (key ~ '^[a-z][a-z0-9_]*$'),
  enabled boolean not null default false,
  description text not null,
  updated_by uuid references public.profiles (id) on delete set null,
  updated_at timestamptz not null default now()
);
create index on public.feature_flags (updated_by);
create trigger set_updated_at before update on public.feature_flags
  for each row execute function private.set_updated_at();

-- A different limit or feature for one account, for example after a support case.
create table public.entitlement_overrides (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles (id) on delete cascade,
  key text not null,
  value jsonb not null,
  reason text not null,
  created_by uuid references public.profiles (id) on delete set null,
  created_at timestamptz not null default now(),
  expires_at timestamptz not null,
  unique (user_id, key)
);
comment on column public.entitlement_overrides.key is 'A key of plans.limits or plans.features.';
create index on public.entitlement_overrides (created_by);

create table public.email_log (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles (id) on delete cascade,
  kind text not null,
  idempotency_key text not null,
  status text not null default 'queued'
    check (status in ('queued', 'sent', 'delivered', 'bounced', 'failed', 'suppressed')),
  provider_message_id text unique,
  error_code text,
  created_at timestamptz not null default now(),
  sent_at timestamptz,
  unique (user_id, idempotency_key)
);
comment on table public.email_log is 'Holds neither the address nor the text of an email.';
create index on public.email_log (user_id, created_at desc);

create table public.support_tickets (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles (id) on delete cascade,
  brand_id uuid references public.brands (id) on delete set null,
  question text not null check (char_length(question) between 1 and 5000),
  assistant_context jsonb not null default '[]',
  status text not null default 'open' check (status in ('open', 'answered', 'closed')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (user_id, id)
);
create index on public.support_tickets (status, created_at);
create index on public.support_tickets (brand_id);
create trigger set_updated_at before update on public.support_tickets
  for each row execute function private.set_updated_at();

create table public.ticket_messages (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles (id) on delete cascade,
  ticket_id uuid not null,
  author text not null check (author in ('user', 'team')),
  body text not null check (char_length(body) between 1 and 5000),
  created_at timestamptz not null default now(),
  foreign key (user_id, ticket_id)
    references public.support_tickets (user_id, id) on delete cascade
);
comment on column public.ticket_messages.user_id is 'The customer, also when the team writes.';
create index on public.ticket_messages (user_id, ticket_id, created_at);

-- Trials and free scans that happened once, so that a new account cannot repeat them (BR-48,
-- BR-51, Q-011). Hashes only. They stay after an account is deleted.
create table public.one_time_claims (
  kind text not null check (kind in ('trial_email', 'trial_domain', 'free_scan_domain')),
  value_hash text not null,
  created_at timestamptz not null default now(),
  primary key (kind, value_hash)
);

-- Access ------------------------------------------------------------------------------------

-- A ticket can name only the user's own brand.
alter table public.support_tickets enable row level security;
create policy own_rows on public.support_tickets to kyro_user
  using (user_id = (select auth.uid()))
  with check (user_id = (select auth.uid()) and (brand_id is null or brand_id in (
    select id from public.brands where user_id = (select auth.uid()))));
grant select, insert, update on public.support_tickets to kyro_user;

-- A customer cannot write as the team.
alter table public.ticket_messages enable row level security;
create policy own_rows on public.ticket_messages for select to kyro_user
  using (user_id = (select auth.uid()));
create policy write_as_user on public.ticket_messages for insert to kyro_user
  with check (user_id = (select auth.uid()) and author = 'user');
grant select, insert on public.ticket_messages to kyro_user;

alter table public.admin_roles enable row level security;
alter table public.audit_log enable row level security;
alter table public.feature_flags enable row level security;
alter table public.entitlement_overrides enable row level security;
alter table public.email_log enable row level security;
alter table public.one_time_claims enable row level security;

revoke update, delete, truncate on public.audit_log from service_role;
