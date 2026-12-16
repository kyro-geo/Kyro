-- The credit ledger (D-017, BR-12, Algorithm 3) and counted limits (BR-44, BR-46).
--
-- credit_grants        Credits received: the monthly allowance, top-ups and adjustments.
-- credit_reservations  One row per paid action: reserved, then charged or released. A charge is
--                      refunded if the user rejects every edit.
-- credit_entries       Append-only. The only way that a balance changes.
--
-- Only the functions below write to these tables. Each one locks the account first, so two
-- requests can never spend the same credit, and each one can be retried safely.

create table public.credit_grants (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles (id) on delete cascade,
  kind text not null check (kind in ('monthly', 'top_up', 'adjustment')),
  credits integer not null check (credits > 0),
  remaining integer not null default 0,
  valid_from timestamptz not null,
  expires_at timestamptz not null,
  idempotency_key text not null,
  created_at timestamptz not null default now(),
  revoked_at timestamptz,
  check (remaining between 0 and credits),
  check (expires_at > valid_from),
  unique (user_id, id),
  unique (user_id, idempotency_key)
);
comment on column public.credit_grants.remaining is
  'Sum of the entries, kept by a trigger. The check stops any balance from going below zero.';

comment on column public.credit_grants.revoked_at is
  'Set when the payment was refunded or disputed. What is left can no longer be spent.';

create table public.credit_reservations (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles (id) on delete cascade,
  brand_id uuid references public.brands (id) on delete set null,
  action text not null references public.credit_costs (action),
  quantity integer not null check (quantity > 0),
  credits integer not null check (credits >= 0),
  charged_credits integer,
  state text not null default 'reserved'
    check (state in ('reserved', 'charged', 'released', 'refunded')),
  reason text,
  idempotency_key text not null,
  created_at timestamptz not null default now(),
  expires_at timestamptz not null,
  settled_at timestamptz,
  check (charged_credits between 0 and credits),
  check ((state in ('charged', 'refunded')) = (charged_credits is not null)),
  check ((state = 'reserved') = (settled_at is null)),
  unique (user_id, id),
  unique (user_id, idempotency_key)
);
create index on public.credit_reservations (expires_at) where state = 'reserved';
create index on public.credit_reservations (brand_id);

create table public.credit_entries (
  id bigint generated always as identity primary key,
  user_id uuid not null references public.profiles (id) on delete cascade,
  grant_id uuid not null,
  reservation_id uuid,
  kind text not null check (kind in ('grant', 'reserve', 'release', 'charge', 'refund')),
  amount integer not null,
  created_at timestamptz not null default now(),
  check (case when kind in ('reserve', 'charge') then amount < 0 else amount > 0 end),
  check ((kind = 'grant') = (reservation_id is null)),
  -- Each step happens at most once, even if a function had a mistake.
  unique nulls not distinct (grant_id, reservation_id, kind),
  foreign key (user_id, grant_id)
    references public.credit_grants (user_id, id) on delete cascade,
  foreign key (user_id, reservation_id)
    references public.credit_reservations (user_id, id) on delete cascade
);
create index on public.credit_entries (user_id, id);
create index on public.credit_entries (reservation_id);

-- Scans, spot-checks, drafts and other limits counted per day, week or month.
create table public.usage_events (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles (id) on delete cascade,
  metric text not null check (metric ~ '^[a-z][a-z_]*$'),
  scope text not null default '',
  period_start date not null,
  amount integer not null check (amount > 0),
  idempotency_key text not null,
  created_at timestamptz not null default now(),
  released_at timestamptz,
  unique (user_id, metric, idempotency_key)
);
comment on column public.usage_events.scope is
  'Empty for a limit of the whole account, or the brand or section that the limit applies to.';
create index on public.usage_events (user_id, metric, scope, period_start);

-- Rules that hold for every role, including the owner ---------------------------------------

create function private.refuse_history_change() returns trigger
language plpgsql security definer set search_path = ''
as $$
begin
  -- Deleting the account removes its rows (BR-17).
  if tg_op = 'DELETE' and not exists (select from public.profiles where id = old.user_id) then
    return old;
  end if;
  raise exception '% cannot be changed or deleted', tg_table_name
    using errcode = 'restrict_violation';
end
$$;

create trigger append_only before update or delete on public.credit_entries
  for each row execute function private.refuse_history_change();
create trigger no_delete before delete on public.credit_grants
  for each row execute function private.refuse_history_change();
create trigger no_delete before delete on public.credit_reservations
  for each row execute function private.refuse_history_change();

create function private.check_grant_change() returns trigger
language plpgsql set search_path = ''
as $$
begin
  if tg_op = 'INSERT' then
    if new.remaining <> 0 then
      raise exception 'a grant starts empty; an entry fills it' using errcode = 'restrict_violation';
    end if;
  elsif pg_trigger_depth() > 1 then
    null;  -- The update that apply_credit_entry makes.
  elsif old.revoked_at is not null or new.revoked_at is null
     or to_jsonb(new) - 'revoked_at' <> to_jsonb(old) - 'revoked_at' then
    raise exception 'credit_grants can only be revoked' using errcode = 'restrict_violation';
  end if;
  return new;
end
$$;
create trigger check_change before insert or update on public.credit_grants
  for each row execute function private.check_grant_change();

create function private.refuse_truncate() returns trigger
language plpgsql set search_path = ''
as $$
begin
  raise exception '% cannot be truncated', tg_table_name using errcode = 'restrict_violation';
end
$$;
create trigger no_truncate before truncate on public.credit_entries
  for each statement execute function private.refuse_truncate();

create function private.check_reservation_change() returns trigger
language plpgsql set search_path = ''
as $$
begin
  if (new.id, new.user_id, new.action, new.quantity, new.credits, new.idempotency_key)
     is distinct from
     (old.id, old.user_id, old.action, old.quantity, old.credits, old.idempotency_key)
     or (old.state <> 'reserved' and (new.charged_credits, new.settled_at)
         is distinct from (old.charged_credits, old.settled_at))
     or (new.state <> old.state and (old.state, new.state) not in (
       ('reserved', 'charged'), ('reserved', 'released'), ('charged', 'refunded'))) then
    raise exception 'reservation % cannot change from % to %', old.id, old.state, new.state
      using errcode = 'restrict_violation';
  end if;
  return new;
end
$$;
create trigger check_change before update on public.credit_reservations
  for each row execute function private.check_reservation_change();

create function private.apply_credit_entry() returns trigger
language plpgsql security definer set search_path = ''
as $$
begin
  update public.credit_grants set remaining = remaining + new.amount where id = new.grant_id;
  return null;
end
$$;
create trigger apply_credit_entry after insert on public.credit_entries
  for each row execute function private.apply_credit_entry();

-- Functions ---------------------------------------------------------------------------------

-- Does not block foreign key checks, so other work of the account continues. Every statement after
-- the lock must see what the previous holder committed, which only READ COMMITTED gives.
create function private.lock_account(p_user_id uuid) returns void
language plpgsql security definer set search_path = ''
as $$
begin
  if current_setting('transaction_isolation') <> 'read committed' then
    raise exception 'the ledger needs a read committed transaction'
      using errcode = 'feature_not_supported';
  end if;
  perform from public.profiles where id = p_user_id for no key update;
  if not found then
    raise exception 'no such account' using errcode = 'no_data_found';
  end if;
end
$$;

create function private.available_credits(p_user_id uuid) returns integer
language sql stable security definer set search_path = ''
as $$
  select coalesce(sum(remaining), 0)::integer from public.credit_grants
  where user_id = p_user_id and valid_from <= now() and expires_at > now()
    and revoked_at is null
$$;

create function private.grant_credits(
  p_user_id uuid, p_kind text, p_credits integer, p_valid_from timestamptz,
  p_expires_at timestamptz, p_idempotency_key text
) returns public.credit_grants
language plpgsql security definer set search_path = ''
as $$
declare
  result public.credit_grants;
begin
  perform private.lock_account(p_user_id);
  select * into result from public.credit_grants
    where user_id = p_user_id and idempotency_key = p_idempotency_key;
  if found then
    if (result.kind, result.credits) is distinct from (p_kind, p_credits) then
      raise exception 'key % was used for another grant', p_idempotency_key
        using errcode = 'unique_violation';
    end if;
    return result;
  end if;

  insert into public.credit_grants
    (user_id, kind, credits, valid_from, expires_at, idempotency_key)
    values (p_user_id, p_kind, p_credits, p_valid_from, p_expires_at, p_idempotency_key)
    returning * into result;
  insert into public.credit_entries (user_id, grant_id, kind, amount)
    values (p_user_id, result.id, 'grant', p_credits);
  select * into result from public.credit_grants where id = result.id;
  return result;
end
$$;

-- The payment for these credits was refunded or disputed. Credits that were already spent stay
-- spent, and a reservation that holds some can still be charged.
create function private.revoke_grant(p_grant_id uuid) returns public.credit_grants
language plpgsql security definer set search_path = ''
as $$
declare
  result public.credit_grants;
begin
  select * into result from public.credit_grants where id = p_grant_id;
  if not found then
    raise exception 'no such grant' using errcode = 'no_data_found';
  end if;
  perform private.lock_account(result.user_id);
  update public.credit_grants set revoked_at = now() where id = p_grant_id and revoked_at is null;
  select * into result from public.credit_grants where id = p_grant_id;
  return result;
end
$$;

-- Takes credits in the order of BR-12: monthly first, then by expiry. Credits that this reservation
-- held in a grant that has ended come before both, because nothing else can use them. Only the
-- amount that it held can still pay.
create function private.take_credits(
  p_reservation public.credit_reservations, p_kind text, p_credits integer
) returns void
language plpgsql security definer set search_path = ''
as $$
declare
  source record;
  needed integer := p_credits;
  part integer;
begin
  for source in
    select g.id, case when live then g.remaining else least(g.remaining, held) end as usable
    from public.credit_grants g
    cross join lateral (
      select g.valid_from <= now() and g.expires_at > now() and g.revoked_at is null as live
    ) l
    cross join lateral (
      select coalesce(-sum(e.amount), 0) as held from public.credit_entries e
      where e.grant_id = g.id and e.reservation_id = p_reservation.id and e.kind = 'reserve'
    ) h
    where g.user_id = p_reservation.user_id and g.remaining > 0 and (live or held > 0)
    order by live, g.kind <> 'monthly', g.expires_at, g.id
  loop
    exit when needed = 0;
    part := least(needed, source.usable);
    insert into public.credit_entries (user_id, grant_id, reservation_id, kind, amount)
      values (p_reservation.user_id, source.id, p_reservation.id, p_kind, -part);
    needed := needed - part;
  end loop;
  if needed > 0 then
    raise exception 'not enough credits' using errcode = 'check_violation';
  end if;
end
$$;

create function private.give_back_credits(
  p_reservation public.credit_reservations, p_taken_by text, p_kind text
) returns void
language sql security definer set search_path = ''
as $$
  insert into public.credit_entries (user_id, grant_id, reservation_id, kind, amount)
  select user_id, grant_id, reservation_id, p_kind, -amount from public.credit_entries
  where reservation_id = p_reservation.id and kind = p_taken_by
$$;

-- Returns no row when the balance is too low: the API answers 402. A retry with the same key
-- returns the first reservation, whatever its state. The price comes from credit_costs.
create function private.reserve_credits(
  p_user_id uuid, p_brand_id uuid, p_action text, p_quantity integer,
  p_idempotency_key text, p_hold interval default '1 hour'
) returns setof public.credit_reservations
language plpgsql security definer set search_path = ''
as $$
declare
  result public.credit_reservations;
  cost integer;
begin
  perform private.lock_account(p_user_id);
  select * into result from public.credit_reservations
    where user_id = p_user_id and idempotency_key = p_idempotency_key;
  if found then
    -- The brand is null once it has been deleted.
    if (result.action, result.quantity) is distinct from (p_action, p_quantity)
       or result.brand_id <> p_brand_id then
      raise exception 'key % was used for another action', p_idempotency_key
        using errcode = 'unique_violation';
    end if;
    return next result;
    return;
  end if;

  if not exists (select from public.brands where id = p_brand_id and user_id = p_user_id) then
    raise exception 'no such brand' using errcode = 'no_data_found';
  end if;
  select credits * p_quantity into strict cost from public.credit_costs where action = p_action;
  if cost > private.available_credits(p_user_id) then
    return;
  end if;

  insert into public.credit_reservations
    (user_id, brand_id, action, quantity, credits, idempotency_key, expires_at)
    values (p_user_id, p_brand_id, p_action, p_quantity, cost, p_idempotency_key, now() + p_hold)
    returning * into result;
  perform private.take_credits(result, 'reserve', cost);
  return next result;
end
$$;

create function private.lock_reservation(p_reservation_id uuid)
returns public.credit_reservations
language plpgsql security definer set search_path = ''
as $$
declare
  result public.credit_reservations;
begin
  select * into result from public.credit_reservations where id = p_reservation_id;
  if not found then
    raise exception 'no such reservation' using errcode = 'no_data_found';
  end if;
  perform private.lock_account(result.user_id);
  -- Again, because it may have been settled while this waited for the lock.
  select * into strict result from public.credit_reservations where id = p_reservation_id;
  return result;
end
$$;

-- Call in the transaction that saves the result. p_delivered is for a batch that was delivered
-- in part: the rest is released.
create function private.charge_credits(p_reservation_id uuid, p_delivered integer default null)
returns public.credit_reservations
language plpgsql security definer set search_path = ''
as $$
declare
  result public.credit_reservations := private.lock_reservation(p_reservation_id);
  delivered integer := coalesce(p_delivered, result.quantity);
  cost integer;
begin
  if delivered not between 1 and result.quantity then
    raise exception 'delivered must be between 1 and %', result.quantity
      using errcode = 'invalid_parameter_value';
  end if;
  -- The price at the time of the reservation.
  cost := result.credits / result.quantity * delivered;
  if result.state = 'charged' and result.charged_credits = cost then
    return result;
  end if;
  if result.state <> 'reserved' then
    raise exception 'reservation % is already %', result.id, result.state
      using errcode = 'object_not_in_prerequisite_state';
  end if;

  perform private.give_back_credits(result, 'reserve', 'release');
  perform private.take_credits(result, 'charge', cost);
  update public.credit_reservations
    set state = 'charged', charged_credits = cost, settled_at = now()
    where id = result.id returning * into result;
  return result;
end
$$;

-- The provider failed, or nothing was delivered.
create function private.release_credits(p_reservation_id uuid, p_reason text)
returns public.credit_reservations
language plpgsql security definer set search_path = ''
as $$
declare
  result public.credit_reservations := private.lock_reservation(p_reservation_id);
begin
  if result.state = 'released' then
    return result;
  end if;
  if result.state <> 'reserved' then
    raise exception 'reservation % is already %', result.id, result.state
      using errcode = 'object_not_in_prerequisite_state';
  end if;
  perform private.give_back_credits(result, 'reserve', 'release');
  update public.credit_reservations
    set state = 'released', reason = p_reason, settled_at = now()
    where id = result.id returning * into result;
  return result;
end
$$;

-- The user rejected every edit after delivery. Credits return to the grant they came from, so
-- monthly credits of a past month do not roll over.
create function private.refund_credits(p_reservation_id uuid, p_reason text)
returns public.credit_reservations
language plpgsql security definer set search_path = ''
as $$
declare
  result public.credit_reservations := private.lock_reservation(p_reservation_id);
begin
  if result.state = 'refunded' then
    return result;
  end if;
  if result.state <> 'charged' then
    raise exception 'reservation % is %, not charged', result.id, result.state
      using errcode = 'object_not_in_prerequisite_state';
  end if;
  perform private.give_back_credits(result, 'charge', 'refund');
  update public.credit_reservations set state = 'refunded', reason = p_reason
    where id = result.id returning * into result;
  return result;
end
$$;

-- For a job: frees what a crashed worker left behind. Returns how many it released. It keeps the
-- locks of those accounts until it commits, so run it often with a small limit.
create function private.release_expired_reservations(p_limit integer default 50) returns integer
language plpgsql security definer set search_path = ''
as $$
declare
  candidate uuid;
  reservation public.credit_reservations;
  released integer := 0;
begin
  for candidate in
    -- In account order, so two runs of the job cannot wait for each other.
    select id from (
      select id, user_id from public.credit_reservations
      where state = 'reserved' and expires_at <= now() order by expires_at limit p_limit) due
    order by user_id, id
  loop
    begin
      reservation := private.lock_reservation(candidate);
      if reservation.state = 'reserved' then
        perform private.release_credits(candidate, 'expired');
        released := released + 1;
      end if;
    exception when no_data_found then
      null;  -- The account was deleted in the meantime.
    end;
  end loop;
  return released;
end
$$;

-- Counts an action against a limit. False means the limit is reached. The caller passes the limit
-- of the plan; null means no limit. A retry with the same key counts once.
-- After release_allowance, a new attempt needs a new key.
create function private.use_allowance(
  p_user_id uuid, p_metric text, p_scope text, p_period_start date,
  p_amount integer, p_limit integer, p_idempotency_key text
) returns boolean
language plpgsql security definer set search_path = ''
as $$
declare
  existing public.usage_events;
  used integer;
begin
  perform private.lock_account(p_user_id);
  select * into existing from public.usage_events
    where user_id = p_user_id and metric = p_metric and idempotency_key = p_idempotency_key;
  if found then
    if existing.released_at is not null
       or (existing.scope, existing.amount) is distinct from (p_scope, p_amount) then
      raise exception 'key % was already used', p_idempotency_key using errcode = 'unique_violation';
    end if;
    return true;
  end if;

  select coalesce(sum(amount), 0) into used from public.usage_events
    where user_id = p_user_id and metric = p_metric and scope = p_scope
      and period_start = p_period_start and released_at is null;
  if used + p_amount > p_limit then
    return false;
  end if;
  insert into public.usage_events
    (user_id, metric, scope, period_start, amount, idempotency_key)
    values (p_user_id, p_metric, p_scope, p_period_start, p_amount, p_idempotency_key);
  return true;
end
$$;

-- The action failed, so it does not count.
create function private.release_allowance(
  p_user_id uuid, p_metric text, p_idempotency_key text
) returns void
language sql security definer set search_path = ''
as $$
  update public.usage_events set released_at = now()
  where user_id = p_user_id and metric = p_metric and idempotency_key = p_idempotency_key
    and released_at is null
$$;

-- Access ------------------------------------------------------------------------------------

create procedure private.protect_user_table(target regclass, writes text default '')
language plpgsql set search_path = ''
as $$
begin
  execute format('alter table %s enable row level security', target);
  execute format(
    'create policy own_rows on %s to kyro_user
       using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()))', target);
  execute format('grant select %s on %s to kyro_user', writes, target);
end
$$;

call private.protect_user_table('public.credit_grants');
call private.protect_user_table('public.credit_reservations');
call private.protect_user_table('public.credit_entries');
call private.protect_user_table('public.usage_events');

revoke insert, update, delete, truncate on
  public.credit_grants, public.credit_reservations, public.credit_entries, public.usage_events
  from service_role;

grant usage on schema private to service_role;
grant execute on function
  private.available_credits(uuid),
  private.grant_credits(uuid, text, integer, timestamptz, timestamptz, text),
  private.revoke_grant(uuid),
  private.reserve_credits(uuid, uuid, text, integer, text, interval),
  private.charge_credits(uuid, integer),
  private.release_credits(uuid, text),
  private.refund_credits(uuid, text),
  private.release_expired_reservations(integer),
  private.use_allowance(uuid, text, text, date, integer, integer, text),
  private.release_allowance(uuid, text, text)
  to service_role;
