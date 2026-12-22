-- PKR payments through Safepay, one prepaid period at a time (FR-10.5, D-075). Unverified: the
-- adapter stays off (SAFEPAY_ENABLED) until a sandbox payment has been checked (Q-017).

create table public.payment_orders (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles (id) on delete cascade,
  provider text not null check (provider = 'safepay'),
  tracker text not null unique,
  kind text not null check (kind in ('plan', 'top_up')),
  -- new: a first period; renew: the next period of the same plan; upgrade: the prorated
  -- difference to a higher plan for the rest of the current period.
  change text check (change in ('new', 'renew', 'upgrade')),
  plan_id text references public.plans (id),
  period text not null check (period in ('once', 'month', 'year')),
  currency text not null check (currency = 'PKR'),
  amount_minor integer not null check (amount_minor > 0),
  -- An upgrade is priced for one period of one plan: it applies only while both still hold.
  from_plan_id text references public.plans (id),
  for_period_end timestamptz,
  -- stale: paid, but the account changed meanwhile, so it bought nothing; the team refunds it.
  status text not null default 'open'
    check (status in ('open', 'paid', 'failed', 'reversed', 'stale')),
  created_at timestamptz not null default now(),
  paid_at timestamptz,
  check ((kind = 'plan') = (plan_id is not null and change is not null and period <> 'once')),
  check (kind <> 'top_up' or period = 'once'),
  check ((status in ('paid', 'reversed', 'stale')) = (paid_at is not null)),
  check ((change = 'upgrade') = (from_plan_id is not null and for_period_end is not null))
);
comment on table public.payment_orders is
  'What a Safepay payment buys. Applied only when Kyro reads the paid state from Safepay.';
create index on public.payment_orders (user_id);
alter table public.payment_orders enable row level security;
