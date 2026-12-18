-- Phase 4 (D-052): read-only Google Analytics 4 and Search Console data for each brand
-- (FR-8.9, FR-10.17, BR-37, BR-42). One Google consent per brand covers both products; the
-- customer then chooses one GA4 property and one Search Console site.

-- What the customer sees: one row per brand and product. A disconnected product has no row.
create table public.google_connections (
  id uuid primary key default gen_random_uuid(),
  brand_id uuid not null references public.brands (id) on delete cascade,
  provider text not null check (provider in ('ga4', 'gsc')),
  -- The Google account that gave consent, shown in Settings > Connections.
  google_email text,
  -- GA4: "properties/123". Search Console: the siteUrl, such as "sc-domain:example.com".
  -- Null until the customer chooses one.
  property text check (property is null or length(property) between 1 and 500),
  property_name text,
  status text not null default 'choose_property'
    check (status in ('choose_property', 'active', 'reconnect')),
  -- Ours, safe to show: why the last import or token refresh failed.
  error_code text,
  connected_at timestamptz not null default now(),
  -- "Data as of": the last day whose data was imported, in the property's own time zone
  -- (Search Console: Pacific time).
  imported_through date,
  last_import_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (brand_id, provider),
  check (status = 'choose_property' or property is not null)
);
comment on table public.google_connections is
  'Read-only GA4 and Search Console connections, one per brand and product (BR-37, D-052).';
create trigger set_updated_at before update on public.google_connections
  for each row execute function private.set_updated_at();

-- The refresh token of each brand's consent, encrypted by the server with a key that is never in
-- the database (D-052). No customer role can read this table.
create table public.google_tokens (
  brand_id uuid primary key references public.brands (id) on delete cascade,
  ciphertext bytea not null check (length(ciphertext) between 29 and 4096),
  key_id text not null check (length(key_id) between 1 and 50),
  -- The scopes Google granted: the customer may untick one product on the consent screen.
  scopes text[] not null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on table public.google_tokens is
  'Encrypted Google refresh tokens (AES-GCM, key outside the database). Server only (D-052).';
create trigger set_updated_at before update on public.google_tokens
  for each row execute function private.set_updated_at();

-- One consent attempt. The state sent to Google is random; only its hash is stored, and it can be
-- used once, by the same user, for ten minutes (CSRF on the OAuth callback, D-052).
create table public.oauth_states (
  id uuid primary key default gen_random_uuid(),
  state_hash bytea not null unique check (length(state_hash) = 32),
  user_id uuid not null references public.profiles (id) on delete cascade,
  brand_id uuid not null references public.brands (id) on delete cascade,
  created_at timestamptz not null default now(),
  expires_at timestamptz not null default now() + interval '10 minutes',
  used_at timestamptz
);
create index on public.oauth_states (expires_at);
create index on public.oauth_states (brand_id);

-- Search Console, as Google shows it in its Performance report. Daily totals are asked for
-- separately, because rows split by query leave out anonymised queries and undercount (D-052).
create table public.gsc_daily (
  brand_id uuid not null references public.brands (id) on delete cascade,
  date date not null,
  clicks integer not null check (clicks >= 0),
  impressions integer not null check (impressions >= 0),
  position numeric(7, 2) check (position > 0),
  imported_at timestamptz not null default now(),
  primary key (brand_id, date)
);

create table public.gsc_countries (
  brand_id uuid not null references public.brands (id) on delete cascade,
  date date not null,
  -- ISO 3166-1 alpha-3 in upper case, as Search Console names countries.
  country text not null check (country ~ '^[A-Z]{3}$'),
  clicks integer not null check (clicks >= 0),
  impressions integer not null check (impressions >= 0),
  imported_at timestamptz not null default now(),
  primary key (brand_id, date, country)
);

-- Per page and query, for keyword improvement and the Measure tab (Phases 5 and 6).
create table public.gsc_metrics (
  brand_id uuid not null references public.brands (id) on delete cascade,
  date date not null,
  page text not null,
  query text not null,
  clicks integer not null check (clicks >= 0),
  impressions integer not null check (impressions >= 0),
  position numeric(7, 2) check (position > 0),
  imported_at timestamptz not null default now(),
  primary key (brand_id, date, page, query)
);

-- GA4, daily total sessions, as GA4 shows them.
create table public.ga4_daily (
  brand_id uuid not null references public.brands (id) on delete cascade,
  date date not null,
  sessions integer not null check (sessions >= 0),
  imported_at timestamptz not null default now(),
  primary key (brand_id, date)
);

create table public.ga4_metrics (
  brand_id uuid not null references public.brands (id) on delete cascade,
  date date not null,
  channel text not null,  -- GA4's session default channel group, such as "AI Assistant".
  source text not null,  -- GA4's session source, such as "chatgpt.com".
  country text not null,  -- ISO 3166-1 alpha-2, or "(not set)".
  sessions integer not null check (sessions >= 0),
  -- A visit from an AI assistant: GA4's "AI Assistant" channel, or a known assistant's domain.
  -- Undercounted: many assistants send no referrer (R-15, BR-37).
  ai_referral boolean not null,
  imported_at timestamptz not null default now(),
  primary key (brand_id, date, channel, source, country)
);

-- Customers read their own brands' rows. Only the server writes.
call private.protect_brand_table('public.google_connections');
call private.protect_brand_table('public.gsc_daily');
call private.protect_brand_table('public.gsc_countries');
call private.protect_brand_table('public.gsc_metrics');
call private.protect_brand_table('public.ga4_daily');
call private.protect_brand_table('public.ga4_metrics');
alter table public.google_tokens enable row level security;
alter table public.oauth_states enable row level security;
