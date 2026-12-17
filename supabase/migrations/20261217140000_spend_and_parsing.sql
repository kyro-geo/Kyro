-- Daily spend caps (BR-30), and what is needed to read an answer.

-- OpenAI's terms were read on 17 December 2026 and allow this use (D-030). Answers are not shared
-- between customers yet, so may_cache stays off.
update public.engines set enabled = true where id = 'chatgpt';

alter table public.probe_runs
  add column parsed_at timestamptz,
  add column parser_version text,
  add column queued_at timestamptz not null default now(),
  add column searches smallint check (searches >= 0),
  add check (parsed_at is null or (status = 'succeeded' and parser_version is not null));
comment on column public.probe_runs.queued_at is
  'When the job was last sent. A run that still waits long after it was lost and can be sent again.';
comment on column public.probe_runs.parsed_at is
  'Null until the answer has been read for businesses. Only read answers enter a score.';

-- Written before the call, with the highest cost, so a call is in the log even if its job dies.
alter table public.llm_calls
  drop constraint llm_calls_status_check,
  add constraint llm_calls_status_check check (status in ('running', 'succeeded', 'failed'));

-- Holds `p_amount` against both caps, or changes nothing. Returns the cap that stopped it, or null.
-- Call settle_spend with the same day afterwards. If a job dies in between, its amount stays held
-- until the day ends: the cap can be too strict, never too loose.
create function private.reserve_spend(
  p_day date, p_user_id uuid, p_amount numeric, p_user_cap numeric, p_total_cap numeric
) returns text
language plpgsql security definer set search_path = ''
as $$
declare
  total public.spend_counters;
  own public.spend_counters;
begin
  if p_amount is null or p_amount <= 0 or p_user_cap is null or p_total_cap is null then
    raise exception 'a reservation needs an amount and two caps'
      using errcode = 'invalid_parameter_value';
  end if;
  insert into public.spend_counters (day, user_id) values (p_day, null), (p_day, p_user_id)
    on conflict do nothing;
  -- Always the total first, so two reservations cannot wait for each other.
  select * into strict total from public.spend_counters
    where day = p_day and user_id is null for update;
  select * into strict own from public.spend_counters
    where day = p_day and user_id = p_user_id for update;
  if total.reserved_usd + total.spent_usd + p_amount > p_total_cap then
    return 'total';
  end if;
  if own.reserved_usd + own.spent_usd + p_amount > p_user_cap then
    return 'user';
  end if;
  update public.spend_counters set reserved_usd = reserved_usd + p_amount
    where day = p_day and (user_id is null or user_id = p_user_id);
  return null;
end
$$;

-- Replaces a held amount with the real cost, which may be higher than expected.
create function private.settle_spend(
  p_day date, p_user_id uuid, p_reserved numeric, p_spent numeric
) returns void
language plpgsql security definer set search_path = ''
as $$
begin
  perform from public.spend_counters where day = p_day and user_id is null for update;
  update public.spend_counters
    set reserved_usd = reserved_usd - p_reserved, spent_usd = spent_usd + p_spent
    where day = p_day and (user_id is null or user_id = p_user_id);
end
$$;
