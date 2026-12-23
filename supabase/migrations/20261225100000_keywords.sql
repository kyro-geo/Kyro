-- Phase 12: keyword tables on the Competitors page (FR-3.6, FR-3.7, API-32, D-094, D-095).

-- One provider fetch per brand and domain, so a domain is fetched at most once in 7 days.
create table public.keyword_fetches (
  brand_id uuid not null references public.brands (id) on delete cascade,
  provider text not null check (provider in ('dataforseo')),
  domain text not null check (char_length(domain) between 1 and 253),
  status text not null check (status in ('succeeded', 'failed')),
  error_code text,
  rows integer not null default 0 check (rows >= 0),
  fetched_at timestamptz not null default now(),
  primary key (brand_id, provider, domain)
);
call private.protect_brand_table('public.keyword_fetches');
comment on table public.keyword_fetches is
  'The last provider fetch for a brand and domain (D-094). Written by the server only.';

-- Keywords that a domain ranks for, as the provider estimated them. The brand's own domain has
-- competitor_id null. Opportunities are computed from these rows when read.
create table public.keyword_ranks (
  brand_id uuid not null references public.brands (id) on delete cascade,
  domain text not null check (char_length(domain) between 1 and 253),
  competitor_id uuid,
  keyword text not null check (char_length(keyword) between 1 and 200),
  volume integer check (volume >= 0),
  intent text check (intent in ('informational', 'commercial', 'local', 'transactional',
                                'navigational')),
  position integer not null check (position >= 1),
  url text check (url is null or url ~ '^https?://'),
  source text not null default 'dataforseo' check (source in ('dataforseo')),
  fetched_at timestamptz not null default now(),
  primary key (brand_id, domain, keyword),
  foreign key (brand_id, competitor_id) references public.competitors (brand_id, id)
    on delete cascade
);
call private.protect_brand_table('public.keyword_ranks');
create index on public.keyword_ranks (brand_id, keyword);
comment on table public.keyword_ranks is
  'Estimates from DataForSEO, cached for 7 days (FR-3.6, D-094). Written by the server only.';

-- Keyword rows can become tasks (FR-3.8): Optimize uses source 'keyword'.
