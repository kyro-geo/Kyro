-- Subscriptions, invoices, payment events and the cost of outside services.

create table public.subscriptions (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles (id) on delete cascade,
  plan_id text not null references public.plans (id),
  provider text check (provider in ('stripe', 'safepay')),
  provider_customer_id text,
  provider_subscription_id text,
  livemode boolean not null default false,
  currency text check (currency in ('USD', 'PKR')),
  period text check (period in ('month', 'year')),
  status text not null check (status in ('trialing', 'active', 'past_due', 'ended')),
  current_period_start timestamptz not null,
  current_period_end timestamptz not null,
  trial_end timestamptz,
  past_due_since timestamptz,
  cancel_at_period_end boolean not null default false,
  scheduled_plan_id text references public.plans (id),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  check (current_period_end > current_period_start),
  -- Only a trial has no payment provider (BR-48).
  check (num_nulls(provider, currency, period) = 0
         or (trial_end is not null and status in ('trialing', 'ended'))),
  check (status <> 'trialing' or trial_end is not null),
  -- Start of the 7-day grace period (BR-52). Clear it when a payment arrives.
  check (status <> 'past_due' or past_due_since is not null),
  check (status <> 'active' or past_due_since is null),
  unique (provider, provider_subscription_id)
);
comment on table public.subscriptions is
  'An account without a trialing, active or past_due row is on Free.';
-- To replace a subscription, end the old row in the same transaction.
create unique index subscriptions_one_current on public.subscriptions (user_id)
  where status <> 'ended';
create unique index subscriptions_one_trial on public.subscriptions (user_id)
  where trial_end is not null;
create index on public.subscriptions (user_id);
create trigger set_updated_at before update on public.subscriptions
  for each row execute function private.set_updated_at();

create table public.subscription_add_ons (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles (id) on delete cascade,
  add_on_id text not null references public.add_ons (id),
  quantity integer not null default 1 check (quantity > 0),
  status text not null check (status in ('active', 'past_due', 'ended')),
  provider_item_id text unique,
  current_period_end timestamptz not null,
  created_at timestamptz not null default now()
);
create unique index subscription_add_ons_one_current
  on public.subscription_add_ons (user_id, add_on_id) where status <> 'ended';
create index on public.subscription_add_ons (user_id);

-- Kept without the user after the account is deleted, because the accounts need the amounts.
create table public.invoices (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references public.profiles (id) on delete set null,
  provider text not null check (provider in ('stripe', 'safepay')),
  provider_invoice_id text not null,
  livemode boolean not null,
  currency text not null check (currency in ('USD', 'PKR')),
  amount_minor integer not null,
  tax_minor integer not null default 0,
  status text not null check (status in ('open', 'paid', 'failed', 'refunded', 'void')),
  issued_at timestamptz not null,
  unique (provider, provider_invoice_id)
);
create index on public.invoices (user_id, issued_at desc);

-- One row per event, however often it is delivered. The handler inserts the row if it is missing,
-- locks it, stops if it is already processed or ignored, and otherwise applies the event and marks
-- the row in the same transaction. A failed event is therefore tried again.
create table public.webhook_events (
  provider text not null check (provider in ('stripe', 'safepay', 'github')),
  event_id text not null,
  type text not null,
  livemode boolean not null default false,
  status text not null default 'received'
    check (status in ('received', 'processed', 'ignored', 'failed')),
  attempts integer not null default 0 check (attempts >= 0),
  error text,
  payload jsonb,
  received_at timestamptz not null default now(),
  processed_at timestamptz,
  primary key (provider, event_id)
);
comment on column public.webhook_events.payload is
  'May hold personal data: cleared once the event is processed.';
create index on public.webhook_events (received_at) where status in ('received', 'failed');

-- Every paid call to an outside service, not only language models (BR-30, NFR-15).
create table public.llm_calls (
  id uuid primary key default gen_random_uuid(),
  user_id uuid references public.profiles (id) on delete set null,
  brand_id uuid references public.brands (id) on delete set null,
  provider text not null,
  model_id text not null,
  purpose text not null,
  tokens_in integer not null default 0 check (tokens_in >= 0),
  tokens_cached integer not null default 0 check (tokens_cached between 0 and tokens_in),
  tokens_out integer not null default 0 check (tokens_out >= 0),
  searches integer not null default 0 check (searches >= 0),
  cost_usd numeric(12, 6) not null check (cost_usd >= 0),
  status text not null check (status in ('succeeded', 'failed')),
  error_code text,
  latency_ms integer check (latency_ms >= 0),
  correlation_id text,
  created_at timestamptz not null default now()
);
comment on column public.llm_calls.model_id is 'The exact model that answered.';
create index on public.llm_calls (created_at);
create index on public.llm_calls (user_id, created_at);
create index on public.llm_calls (brand_id);

create table public.spend_counters (
  day date not null,
  user_id uuid references public.profiles (id) on delete cascade,
  reserved_usd numeric(12, 6) not null default 0 check (reserved_usd >= 0),
  spent_usd numeric(12, 6) not null default 0 check (spent_usd >= 0),
  unique nulls not distinct (day, user_id)
);
comment on table public.spend_counters is
  'Daily spend in UTC, for the caps of BR-30. A null user is the total of the whole service.';
create index on public.spend_counters (user_id);

call private.protect_user_table('public.subscriptions');
call private.protect_user_table('public.subscription_add_ons');
call private.protect_user_table('public.invoices');
alter table public.webhook_events enable row level security;
alter table public.llm_calls enable row level security;
alter table public.spend_counters enable row level security;
