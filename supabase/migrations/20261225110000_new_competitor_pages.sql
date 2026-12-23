-- Phase 12: new competitor pages by a daily sitemap diff (FR-3.5, BR-9, FT-16, D-096).

-- Every page address seen in a competitor's sitemap. The first check of a competitor records its
-- existing pages as the baseline: they are not "new".
create table public.competitor_pages_seen (
  brand_id uuid not null references public.brands (id) on delete cascade,
  competitor_id uuid not null,
  url text not null check (url ~ '^https?://' and octet_length(url) <= 2048),
  baseline boolean not null,
  first_seen_at timestamptz not null default now(),
  primary key (brand_id, competitor_id, url),
  foreign key (brand_id, competitor_id) references public.competitors (brand_id, id)
    on delete cascade
);
call private.protect_brand_table('public.competitor_pages_seen');
create index on public.competitor_pages_seen (brand_id, first_seen_at desc) where not baseline;
comment on table public.competitor_pages_seen is
  'Addresses from competitor sitemaps (FR-3.5). Written by the server only.';

-- The last daily check of each competitor, with the reason when its sitemap could not be read.
create table public.sitemap_checks (
  brand_id uuid not null references public.brands (id) on delete cascade,
  competitor_id uuid not null,
  status text not null check (status in ('succeeded', 'skipped')),
  error_code text check (error_code is null or error_code in (
    'robots_unreachable', 'no_sitemap', 'invalid_sitemap', 'blocked_by_robots', 'fetch_failed')),
  urls integer not null default 0 check (urls >= 0),
  new_urls integer not null default 0 check (new_urls >= 0),
  truncated boolean not null default false,
  checked_at timestamptz not null default now(),
  primary key (brand_id, competitor_id),
  foreign key (brand_id, competitor_id) references public.competitors (brand_id, id)
    on delete cascade,
  check ((status = 'skipped') = (error_code is not null))
);
call private.protect_brand_table('public.sitemap_checks');
comment on table public.sitemap_checks is
  'The last sitemap check per competitor (FR-3.5). Written by the server only.';
