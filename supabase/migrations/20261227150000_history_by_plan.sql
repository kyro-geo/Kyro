-- BR-49, D-139: a screen shows only the history that the plan in force includes (30 days on Free,
-- 6 months on Starter, all of it on Pro and Agency). Nothing is deleted here: an upgrade shows the
-- rows again. The rule is in the database, so every screen follows it. The server's own jobs and
-- the export of an account's data still read every row.

-- The oldest moment shown. It repeats the rules of entitlements.py (_plan_in_force and
-- _apply_overrides) and retention.py (_cutoff); supabase/tests/test_history_by_plan.py compares
-- them, so a change on one side alone fails there.
create function private.history_start(p_user_id uuid) returns timestamptz
language sql stable set search_path = ''
as $$
  with current_plan as (
    select coalesce((
      select case
        when s.status = 'trialing' then case when now() < s.trial_end then s.plan_id end
        when s.cancel_at_period_end and now() >= s.current_period_end then null
        when s.status = 'active' and now() < s.current_period_end + interval '7 days' then s.plan_id
        when s.status = 'past_due' and now() < s.past_due_since + interval '7 days' then s.plan_id
      end
      from public.subscriptions s where s.user_id = p_user_id and s.status <> 'ended'
    ), 'free') as id
  ), kept as (
    select m.metric, coalesce((
      -- An adjustment by the team; one that makes no sense changes nothing.
      select o.value from public.entitlement_overrides o
      where o.user_id = p_user_id and o.key = m.metric and o.expires_at > now()
        and case jsonb_typeof(o.value)
          when 'number' then o.value::text ~ '^\d{1,5}$'
          when 'null' then exists (select from public.plans x where x.limits -> m.metric = 'null')
          else false end
    ), (select p.limits -> m.metric from public.plans p join current_plan c on c.id = p.id)) as value
    from (values ('history_days'), ('history_months')) m (metric)
  ), numbers as (
    select max((value #>> '{}')::int) filter (where metric = 'history_days') as days,
      max((value #>> '{}')::int) filter (where metric = 'history_months') as months
    from kept
  )
  select case
    when days is not null then now() - make_interval(hours => 24 * days)
    when months is not null
      then (now() at time zone 'UTC' - make_interval(months => months)) at time zone 'UTC'
    else '-infinity' end
  from numbers
$$;
grant execute on function private.history_start(uuid) to service_role;

-- The API sets kyro.history_start for each customer request, beside the user's ID and before it
-- gives up the server's rights (db.py), so a customer's role still calls no function. Without the
-- setting nothing is shown.

-- As in retention.py, a week goes only when its last day is past.
do $$
declare
  target text;
begin
  foreach target in array array['probe_runs', 'scores', 'sov_snapshots'] loop
    execute format(
      'create policy history_of_plan on public.%I as restrictive for select to kyro_user using '
      '(week >= (select current_setting(''kyro.history_start'', true)::timestamptz - interval ''6 days''))', target);
  end loop;
  foreach target in array
    array['ga4_daily', 'ga4_metrics', 'gsc_daily', 'gsc_countries', 'gsc_metrics'] loop
    execute format(
      'create policy history_of_plan on public.%I as restrictive for select to kyro_user using '
      '(date >= (select current_setting(''kyro.history_start'', true)::timestamptz))', target);
  end loop;
end
$$;
create policy history_of_plan on public.spot_checks as restrictive for select to kyro_user
  using (created_at >= (select current_setting('kyro.history_start', true)::timestamptz));
-- The details of a hidden answer are hidden with it.
do $$
declare
  target text;
begin
  foreach target in array array['mentions', 'citations', 'claims'] loop
    execute format(
      'create policy history_of_plan on public.%1$I as restrictive for select to kyro_user using '
      '(exists (select from public.probe_runs r where r.id = %1$I.run_id))', target);
  end loop;
end
$$;
