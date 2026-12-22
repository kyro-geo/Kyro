-- Phase 8: trials, plan changes and the payment providers' records (FR-10.6, FR-10.15, D-074, D-076).

-- Why a brand was archived. A brand archived by a downgrade returns on re-upgrade (FR-10.13); one
-- the owner archived does not. Customers have no update right on this column (the measurement
-- migration grants them named columns only), and while it is set the brand cannot be made live.
alter table public.brands add column archive_reason text
  check (archive_reason in ('user', 'plan_limit'));
alter table public.brands add constraint brands_archive_reason_needs_archive
  check (archive_reason is null or archived_at is not null);
comment on column public.brands.archive_reason is
  'plan_limit: archived by a downgrade (Algorithm 15, step 5), restored on re-upgrade.';

-- The payment provider's customer of each account. Written by the server only.
create table public.billing_customers (
  user_id uuid not null references public.profiles (id) on delete cascade,
  provider text not null check (provider in ('stripe', 'safepay')),
  customer_id text not null,
  livemode boolean not null default false,
  created_at timestamptz not null default now(),
  primary key (user_id, provider),
  unique (provider, customer_id)
);
call private.protect_user_table('public.billing_customers');

-- What the Plan & billing tab shows of each invoice (FR-10.10).
alter table public.invoices
  add column number text,
  add column description text,
  add column hosted_url text check (hosted_url ~ '^https://'),
  add column pdf_url text check (pdf_url ~ '^https://');
comment on column public.invoices.hosted_url is 'The provider''s own invoice page, if any.';
