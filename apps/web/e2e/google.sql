-- Made-up Google data for the browser test. Never used anywhere else.
\set ON_ERROR_STOP on
begin;
select b.id as brand, b.user_id as owner from brands b join auth.users u on u.id = b.user_id
  where u.email = :'email' \gset
-- Back on the Starter trial that results.sql ended: Google data needs Starter (one trial per account).
update subscriptions set status = 'trialing', trial_end = now() + interval '14 days',
    current_period_start = now(), current_period_end = now() + interval '14 days'
  where user_id = :'owner' and trial_end is not null;
insert into google_connections (brand_id, provider, google_email, property, property_name, status,
                                imported_through, last_import_at)
  values (:'brand', 'ga4', 'owner@example.test', 'properties/1', 'Example Dental website', 'active',
          current_date - 1, now()),
         (:'brand', 'gsc', 'owner@example.test', 'sc-domain:example-dental.example',
          'example-dental.example', 'active', current_date - 3, now());
insert into ga4_daily (brand_id, date, sessions)
  select :'brand', d::date, 40 + (extract(day from d)::int % 7) * 5
  from generate_series(current_date - 30, current_date - 1, interval '1 day') d;
insert into ga4_metrics (brand_id, date, channel, source, country, sessions, ai_referral) values
  (:'brand', current_date - 2, 'AI Assistant', 'chatgpt.com', 'PK', 7, true),
  (:'brand', current_date - 5, 'Referral', 'perplexity.ai', 'PK', 3, true),
  (:'brand', current_date - 2, 'Organic Search', 'google', 'PK', 300, false),
  (:'brand', current_date - 2, 'Direct', '(direct)', 'AE', 120, false);
insert into gsc_daily (brand_id, date, clicks, impressions, position)
  select :'brand', d::date, 10 + (extract(day from d)::int % 5), 400, 9.5
  from generate_series(current_date - 32, current_date - 3, interval '1 day') d;
insert into gsc_countries (brand_id, date, country, clicks, impressions) values
  (:'brand', current_date - 3, 'PAK', 12, 380), (:'brand', current_date - 3, 'ARE', 2, 20);
commit;
