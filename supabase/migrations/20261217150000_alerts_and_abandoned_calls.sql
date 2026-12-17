-- Alerts for the team (SEC-6, FR-10.8, CLAUDE.md Section 8), and the end of paid calls that a
-- crashed worker left "running" (D-035).

create table public.ops_alerts (
  id bigint generated always as identity primary key,
  kind text not null check (kind ~ '^[a-z][a-z_]*$'),
  key text not null default '',
  message text not null,
  detail jsonb not null default '{}',
  occurrences integer not null default 1 check (occurrences > 0),
  first_at timestamptz not null default now(),
  last_at timestamptz not null default now(),
  notified_at timestamptz,
  resolved_at timestamptz,
  resolved_by uuid references public.profiles (id) on delete set null
);
comment on table public.ops_alerts is
  'One open row per kind and key; repeats count up. Shown in the admin console.';
comment on column public.ops_alerts.detail is 'Never personal data.';
comment on column public.ops_alerts.notified_at is 'When the team was emailed; null until email exists.';
create unique index ops_alerts_open on public.ops_alerts (kind, key) where resolved_at is null;
create index on public.ops_alerts (last_at);
create index on public.ops_alerts (resolved_by);
alter table public.ops_alerts enable row level security;

-- Opens an alert, or counts a repeat of the open one. Returns its ID.
create function private.raise_alert(
  p_kind text, p_key text, p_message text, p_detail jsonb default '{}'
) returns bigint
language sql security definer set search_path = ''
as $$
  insert into public.ops_alerts (kind, key, message, detail)
    values (p_kind, p_key, p_message, p_detail)
  on conflict (kind, key) where resolved_at is null do update
    set occurrences = public.ops_alerts.occurrences + 1, last_at = now(),
        message = excluded.message, detail = excluded.detail
  returning id
$$;

-- A call that is still "running" after `p_older_than` belongs to a worker that died. It is marked
-- failed and keeps its highest cost, which moves from held to spent: the provider may have billed
-- it (D-030). Returns how many calls it ended.
create function private.settle_abandoned_calls(p_older_than interval default '1 hour')
returns integer
language plpgsql security definer set search_path = ''
as $$
declare
  call record;
  ended integer := 0;
begin
  for call in
    select id, user_id, cost_usd, (created_at at time zone 'UTC')::date as day
    from public.llm_calls
    where status = 'running' and created_at < now() - p_older_than
    order by created_at
    for update skip locked
  loop
    update public.llm_calls set status = 'failed', error_code = 'abandoned' where id = call.id;
    perform private.settle_spend(call.day, call.user_id, call.cost_usd, call.cost_usd);
    ended := ended + 1;
  end loop;
  return ended;
end
$$;

create index on public.llm_calls (provider, created_at);
create index on public.llm_calls (created_at) where status = 'running';

grant execute on function
  private.raise_alert(text, text, text, jsonb),
  private.settle_abandoned_calls(interval)
  to service_role;
