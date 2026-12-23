-- Made-up Agency subscription for the browser test. Never used anywhere else.
\set ON_ERROR_STOP on
begin;
select id as account from auth.users where email = :'email' \gset
update subscriptions set status = 'ended' where user_id = :'account';
insert into subscriptions (user_id, plan_id, provider, currency, period, status,
                           current_period_start, current_period_end)
  values (:'account', 'agency', 'stripe', 'USD', 'month', 'active', now() - interval '1 day',
          now() + interval '29 days');
commit;
