-- Accounts, brands and crawled content.
--
-- Every table below a brand repeats brand_id and refers to its parent by (brand_id, id).
-- The database therefore refuses a row that mixes two brands, even from trusted code.

create table public.profiles (
  id uuid primary key references auth.users (id) on delete cascade,
  display_name text check (char_length(display_name) <= 200),
  timezone text not null default 'UTC',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
comment on column public.profiles.timezone is 'IANA name. Weeks and dates are shown in it.';

create trigger set_updated_at before update on public.profiles
  for each row execute function private.set_updated_at();

create function private.create_profile() returns trigger
language plpgsql security definer set search_path = ''
as $$
begin
  insert into public.profiles (id) values (new.id);
  return new;
end
$$;

create trigger create_profile after insert on auth.users
  for each row execute function private.create_profile();

-- Accounts created before this migration.
insert into public.profiles (id) select id from auth.users;

create table public.brands (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles (id) on delete cascade,
  domain text not null check (domain = lower(domain) and domain ~ '^[^\s/:@]+\.[^\s/:@]+$'),
  name text,
  category text,
  city text,
  country text check (country ~ '^[A-Z]{2}$'),
  aliases text[] not null default '{}',
  status text not null default 'setup' check (status in ('setup', 'active', 'archived')),
  archived_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  check ((status = 'archived') = (archived_at is not null))
);
comment on column public.brands.country is 'ISO 3166-1 alpha-2.';
create unique index brands_one_live_per_domain on public.brands (user_id, domain)
  where archived_at is null;
create index on public.brands (user_id);

create trigger set_updated_at before update on public.brands
  for each row execute function private.set_updated_at();

create table public.competitors (
  id uuid primary key default gen_random_uuid(),
  brand_id uuid not null references public.brands (id) on delete cascade,
  domain text not null check (domain = lower(domain) and domain ~ '^[^\s/:@]+\.[^\s/:@]+$'),
  name text,
  aliases text[] not null default '{}',
  created_at timestamptz not null default now(),
  unique (brand_id, id),
  unique (brand_id, domain)
);

create table public.crawls (
  id uuid primary key default gen_random_uuid(),
  brand_id uuid not null references public.brands (id) on delete cascade,
  competitor_id uuid,
  trigger text not null check (trigger in ('setup', 'manual', 'weekly')),
  status text not null default 'queued'
    check (status in ('queued', 'running', 'succeeded', 'partial', 'failed')),
  page_limit integer not null check (page_limit > 0),
  excluded_paths text[] not null default '{}',
  error_code text,
  correlation_id text,
  created_at timestamptz not null default now(),
  started_at timestamptz,
  finished_at timestamptz,
  unique (brand_id, id),
  foreign key (brand_id, competitor_id)
    references public.competitors (brand_id, id) on delete cascade
);
comment on column public.crawls.competitor_id is 'Null for the brand''s own site.';
comment on column public.crawls.excluded_paths is 'Paths that robots.txt does not allow (BR-4).';
create unique index crawls_one_active_per_site on public.crawls (brand_id, competitor_id)
  nulls not distinct where status in ('queued', 'running');
create index on public.crawls (brand_id, created_at desc);

-- One row per address, updated in place by each crawl, so IDs survive a re-crawl (FR-1.10).
create table public.pages (
  id uuid primary key default gen_random_uuid(),
  brand_id uuid not null references public.brands (id) on delete cascade,
  competitor_id uuid,
  last_crawl_id uuid,
  url text not null check (octet_length(url) <= 2048),
  title text,
  text text,
  headings jsonb not null default '[]',
  jsonld jsonb not null default '[]',
  content_hash text,
  embedding extensions.vector(384),
  raw_html_ref text,
  rendered_dom_ref text,
  published_at timestamptz,
  modified_at timestamptz,
  first_seen_at timestamptz not null default now(),
  changed_at timestamptz,
  gone_at timestamptz,
  unique (brand_id, id),
  unique nulls not distinct (brand_id, competitor_id, url),
  foreign key (brand_id, competitor_id)
    references public.competitors (brand_id, id) on delete cascade,
  foreign key (brand_id, last_crawl_id)
    references public.crawls (brand_id, id) on delete set null (last_crawl_id)
);
comment on column public.pages.competitor_id is 'Null for the brand''s own pages.';
comment on column public.pages.gone_at is 'Set when a crawl no longer finds the page.';
create index on public.pages (last_crawl_id);

create table public.page_diagnostics (
  id uuid primary key default gen_random_uuid(),
  brand_id uuid not null references public.brands (id) on delete cascade,
  page_id uuid not null,
  crawl_id uuid not null,
  http_status integer,
  word_count integer check (word_count >= 0),
  flags jsonb not null default '{}',
  query_gap_scores jsonb not null default '{}',
  created_at timestamptz not null default now(),
  unique (page_id, crawl_id),
  foreign key (brand_id, page_id) references public.pages (brand_id, id) on delete cascade,
  foreign key (brand_id, crawl_id) references public.crawls (brand_id, id) on delete cascade
);
create index on public.page_diagnostics (brand_id, crawl_id);
create index on public.page_diagnostics (crawl_id);

create table public.passages (
  id uuid primary key default gen_random_uuid(),
  brand_id uuid not null references public.brands (id) on delete cascade,
  page_id uuid not null,
  stable_id text not null,
  heading_path text[] not null default '{}',
  text text not null,
  content_hash text not null,
  embedding extensions.vector(384),
  removed_at timestamptz,
  unique (brand_id, id),
  unique (page_id, stable_id),
  foreign key (brand_id, page_id) references public.pages (brand_id, id) on delete cascade
);
comment on column public.passages.stable_id is
  'Hash of address, heading path and occurrence (Algorithm 8): unchanged headings keep their ID.';
create index on public.passages (brand_id);
create index passages_embedding on public.passages
  using hnsw (embedding extensions.vector_cosine_ops);

-- Row Level Security ------------------------------------------------------------------------

alter table public.profiles enable row level security;
create policy own_profile on public.profiles to kyro_user
  using (id = (select auth.uid())) with check (id = (select auth.uid()));
grant select, update on public.profiles to kyro_user;

alter table public.brands enable row level security;
create policy own_brand on public.brands to kyro_user
  using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
grant select, insert, update on public.brands to kyro_user;

call private.protect_brand_table('public.competitors', ', insert, update, delete');
call private.protect_brand_table('public.crawls');
call private.protect_brand_table('public.pages');
call private.protect_brand_table('public.page_diagnostics');
call private.protect_brand_table('public.passages');
