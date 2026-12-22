-- Notification preferences (FR-10.18, API-52, D-080, D-083) and what the weekly email needs.
--
-- One row per account, created on the first change; no row means every email is on. Billing emails
-- have no switch: they are always sent on paid plans (FR-10.18). A customer may change the
-- switches; only the server records that an address bounced or complained, which stops every email
-- except billing ones.

create table public.notification_preferences (
  user_id uuid primary key references public.profiles (id) on delete cascade,
  weekly_email boolean not null default true,
  pdf_report boolean not null default true,
  alert_real_change boolean not null default true,
  alert_fix_verified boolean not null default true,
  alert_new_competitor_page boolean not null default true,
  alert_broken_connection boolean not null default true,
  alert_usage_limit boolean not null default true,
  undeliverable text check (undeliverable in ('bounced', 'complained')),
  undeliverable_at timestamptz,
  check ((undeliverable is null) = (undeliverable_at is null)),
  updated_at timestamptz not null default now()
);
comment on column public.notification_preferences.undeliverable is
  'Set by the server from a Resend webhook (a permanent bounce or a spam complaint). Stops every '
  'email except billing ones until the address changes.';
create trigger set_updated_at before update on public.notification_preferences
  for each row execute function private.set_updated_at();

alter table public.notification_preferences enable row level security;
create policy own_rows on public.notification_preferences to kyro_user
  using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
grant select on public.notification_preferences to kyro_user;
-- The customer's own switches only: never the undeliverable columns.
grant insert (user_id, weekly_email, pdf_report, alert_real_change, alert_fix_verified,
              alert_new_competitor_page, alert_broken_connection, alert_usage_limit)
  on public.notification_preferences to kyro_user;
grant update (weekly_email, pdf_report, alert_real_change, alert_fix_verified,
              alert_new_competitor_page, alert_broken_connection, alert_usage_limit)
  on public.notification_preferences to kyro_user;

-- A new address may work: a confirmed email change clears the bounce or complaint mark.
create function private.clear_undeliverable() returns trigger
language plpgsql security definer set search_path = ''
as $$
begin
  update public.notification_preferences
    set undeliverable = null, undeliverable_at = null
    where user_id = new.id and undeliverable is not null;
  return new;
end
$$;

create trigger clear_undeliverable after update of email on auth.users
  for each row when (old.email is distinct from new.email)
  execute function private.clear_undeliverable();

-- The weekly email (FR-8.2) is queued once per brand and week: ref is "<brand id>:<week>".
alter table public.email_log
  add constraint email_log_weekly_ref check (kind <> 'weekly' or ref ~ '^[0-9a-f-]{36}:\d{4}-\d{2}-\d{2}$');

-- Resend's delivery events (bounces and complaints) are stored and applied once, like payments.
alter table public.webhook_events drop constraint webhook_events_provider_check;
alter table public.webhook_events
  add constraint webhook_events_provider_check
  check (provider in ('stripe', 'safepay', 'github', 'resend'));
