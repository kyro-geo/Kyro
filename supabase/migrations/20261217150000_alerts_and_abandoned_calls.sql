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

-- The day whose counters hold the call's money: the guard's day, which can differ from the day of
-- created_at when the call starts at midnight or the clocks differ. Null on older rows.
alter table public.llm_calls add column spend_day date;
comment on column public.llm_calls.spend_day is 'The spend_counters day that holds this call''s cost.';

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
    select id, user_id, cost_usd, coalesce(spend_day, (created_at at time zone 'UTC')::date) as day
    from public.llm_calls
    where status = 'running' and created_at < now() - p_older_than
    order by created_at
    for update skip locked
  loop
    -- Each call on its own: one that cannot be settled stays "running", raises an alert and
    -- never stops the others.
    begin
      if not exists (
        select from public.spend_counters
        where day = call.day and user_id is null and reserved_usd >= call.cost_usd
      ) then
        raise exception 'no hold for this call on %', call.day;
      end if;
      update public.llm_calls set status = 'failed', error_code = 'abandoned' where id = call.id;
      perform private.settle_spend(call.day, call.user_id, call.cost_usd, call.cost_usd);
      ended := ended + 1;
    exception when others then
      perform private.raise_alert(
        'abandoned_call_unsettled', call.id::text,
        'A paid call left running could not be settled: no matching hold in the counters.',
        jsonb_build_object('day', call.day, 'error', sqlstate)
      );
    end;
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
