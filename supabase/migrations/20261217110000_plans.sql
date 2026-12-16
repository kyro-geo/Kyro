-- Plans, limits and prices: the one place that holds them (BR-11, SRS Table 3.3).
-- A change is a new migration, and needs the team's approval (CLAUDE.md, Section 3.4).

create table public.plans (
  id text primary key,
  name text not null,
  rank smallint not null unique,
  on_sale boolean not null default false,
  trial_days integer not null default 0 check (trial_days >= 0),
  engines text[] not null,
  limits jsonb not null,
  features jsonb not null
);
comment on column public.plans.rank is 'Order for upgrades, and for naming the plan a gate requires.';
comment on column public.plans.on_sale is 'Off until its main features work (D-019, Q-007).';
comment on column public.plans.limits is 'Null means no limit.';

create table public.add_ons (
  id text primary key,
  name text not null,
  grants text not null check (grants in ('credits', 'questions')),
  quantity integer not null check (quantity > 0),
  valid_months integer check (valid_months > 0)
);
comment on column public.add_ons.valid_months is 'Null for an add-on that renews every month.';

-- In the smallest unit of the currency: cents and paisa.
create table public.prices (
  plan_id text references public.plans (id),
  add_on_id text references public.add_ons (id),
  currency text not null check (currency in ('USD', 'PKR')),
  period text not null check (period in ('once', 'month', 'year')),
  amount_minor integer not null check (amount_minor >= 0),
  check (num_nonnulls(plan_id, add_on_id) = 1),
  unique nulls not distinct (plan_id, add_on_id, currency, period)
);

create table public.credit_costs (
  action text primary key,
  credits integer not null check (credits >= 0)
);

-- Limits that the SRS does not define use the Q-005 defaults, which the team has not confirmed:
-- page_builder_batch, reddit_drafts_per_brand_day, assistant_messages_day,
-- accuracy_judgments_per_brand_week and first_runs_month.
insert into public.plans (id, name, rank, trial_days, engines, limits, features) values
(
  'free', 'Free', 0, 0, '{gemini}',
  '{
    "brands": 1, "competitors_per_brand": 0, "questions": 10, "spot_checks_month": 0,
    "pages_per_scan": 10, "scans_per_brand_day": 5, "refreshes_per_section_day": 2,
    "credits_month": 0, "offsite_drafts_month": 0, "offsite_gaps_shown": 3,
    "keyword_rows": 0, "history_days": 30, "history_months": null,
    "page_builder_batch": 0, "reddit_drafts_per_brand_day": 0, "assistant_messages_day": 5,
    "accuracy_judgments_per_brand_week": 50, "first_runs_month": 10
  }',
  '{
    "weekly_probing": false, "question_review": false, "google_data": false,
    "ai_queries": "snapshot", "accuracy_check": "snapshot", "share_of_voice": false,
    "topic_gaps": false, "new_competitor_pages": false, "improve_diagnosis": "view",
    "improve_fixes": false, "blog_writer": false, "page_builder": false, "export": false,
    "weekly_email": false, "pdf_report": false, "white_label": false
  }'
),
(
  'starter', 'Starter', 1, 14, '{chatgpt,gemini,perplexity}',
  '{
    "brands": 1, "competitors_per_brand": 2, "questions": 15, "spot_checks_month": 4,
    "pages_per_scan": 50, "scans_per_brand_day": 5, "refreshes_per_section_day": 2,
    "credits_month": 20, "offsite_drafts_month": 30, "offsite_gaps_shown": null,
    "keyword_rows": 10, "history_days": null, "history_months": 6,
    "page_builder_batch": 0, "reddit_drafts_per_brand_day": 5, "assistant_messages_day": 20,
    "accuracy_judgments_per_brand_week": 50, "first_runs_month": 15
  }',
  '{
    "weekly_probing": true, "question_review": true, "google_data": true,
    "ai_queries": "full", "accuracy_check": "full", "share_of_voice": true,
    "topic_gaps": true, "new_competitor_pages": false, "improve_diagnosis": "full",
    "improve_fixes": true, "blog_writer": true, "page_builder": false, "export": true,
    "weekly_email": true, "pdf_report": true, "white_label": false
  }'
),
(
  'pro', 'Pro', 2, 0, '{chatgpt,gemini,perplexity,claude}',
  '{
    "brands": 1, "competitors_per_brand": 5, "questions": 40, "spot_checks_month": 8,
    "pages_per_scan": 100, "scans_per_brand_day": 5, "refreshes_per_section_day": 2,
    "credits_month": 60, "offsite_drafts_month": 150, "offsite_gaps_shown": null,
    "keyword_rows": null, "history_days": null, "history_months": null,
    "page_builder_batch": 20, "reddit_drafts_per_brand_day": 5, "assistant_messages_day": 50,
    "accuracy_judgments_per_brand_week": 50, "first_runs_month": 40
  }',
  '{
    "weekly_probing": true, "question_review": true, "google_data": true,
    "ai_queries": "full", "accuracy_check": "full", "share_of_voice": true,
    "topic_gaps": true, "new_competitor_pages": true, "improve_diagnosis": "full",
    "improve_fixes": true, "blog_writer": true, "page_builder": true, "export": true,
    "weekly_email": true, "pdf_report": true, "white_label": false
  }'
),
(
  'agency', 'Agency', 3, 0, '{chatgpt,gemini,perplexity,claude}',
  '{
    "brands": 5, "competitors_per_brand": 5, "questions": 75, "spot_checks_month": 10,
    "pages_per_scan": 100, "scans_per_brand_day": 5, "refreshes_per_section_day": 2,
    "credits_month": 200, "offsite_drafts_month": 500, "offsite_gaps_shown": null,
    "keyword_rows": null, "history_days": null, "history_months": null,
    "page_builder_batch": 50, "reddit_drafts_per_brand_day": 5, "assistant_messages_day": 100,
    "accuracy_judgments_per_brand_week": 50, "first_runs_month": 75
  }',
  '{
    "weekly_probing": true, "question_review": true, "google_data": true,
    "ai_queries": "full", "accuracy_check": "full", "share_of_voice": true,
    "topic_gaps": true, "new_competitor_pages": true, "improve_diagnosis": "full",
    "improve_fixes": true, "blog_writer": true, "page_builder": true, "export": true,
    "weekly_email": true, "pdf_report": true, "white_label": true
  }'
);

insert into public.add_ons (id, name, grants, quantity, valid_months) values
  ('credits_10', '10 credits', 'credits', 10, 12),
  ('questions_25', '25 extra questions', 'questions', 25, null);

insert into public.prices (plan_id, currency, period, amount_minor) values
  ('free', 'USD', 'month', 0),
  ('free', 'PKR', 'month', 0),
  ('starter', 'USD', 'month', 1900),
  ('starter', 'USD', 'year', 19000),
  ('starter', 'PKR', 'month', 399900),
  ('starter', 'PKR', 'year', 3999000),
  ('pro', 'USD', 'month', 4900),
  ('pro', 'USD', 'year', 49000),
  ('pro', 'PKR', 'month', 999900),
  ('pro', 'PKR', 'year', 9999000),
  ('agency', 'USD', 'month', 9900),
  ('agency', 'USD', 'year', 99000),
  ('agency', 'PKR', 'month', 2099900),
  ('agency', 'PKR', 'year', 20999000);

insert into public.prices (add_on_id, currency, period, amount_minor) values
  ('credits_10', 'USD', 'once', 500),
  ('credits_10', 'PKR', 'once', 140000),
  ('questions_25', 'USD', 'month', 1500),
  ('questions_25', 'PKR', 'month', 299900);

-- faq and json_ld are Q-005 defaults.
insert into public.credit_costs (action, credits) values
  ('rewrite_section', 2),
  ('article', 3),
  ('article_refresh', 3),
  ('page_builder_page', 2),
  ('suggest_metadata', 1),
  ('offsite_draft', 0),
  ('faq', 2),
  ('json_ld', 0);

do $$
declare
  target text;
begin
  foreach target in array array['plans', 'add_ons', 'prices', 'credit_costs'] loop
    execute format('alter table public.%I enable row level security', target);
    execute format('create policy everyone on public.%I for select to kyro_user using (true)', target);
    execute format('grant select on public.%I to kyro_user', target);
    -- Only a migration changes them.
    execute format('revoke insert, update, delete, truncate on public.%I from service_role', target);
  end loop;
end
$$;
