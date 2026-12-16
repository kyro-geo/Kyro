-- What a crawl found besides the pages, and the readiness report made from it (FR-1.9, FR-2.9).

alter table public.crawls
  add column site_host text,
  add column skipped jsonb not null default '{}' check (jsonb_typeof(skipped) = 'object'),
  add column robots_reachable boolean,
  add column blocked_bots text[] not null default '{}',
  add column has_llms_txt boolean,
  add column stopped_early boolean not null default false;
comment on column public.crawls.site_host is 'The host that answered. It may differ from the domain.';
comment on column public.crawls.skipped is 'Addresses that were not stored, each with the reason.';
comment on column public.crawls.robots_reachable is 'False: only the home page was read (FR-1.9).';
comment on column public.crawls.blocked_bots is
  'Search robots of AI assistants that robots.txt keeps away from the home page.';

alter table public.pages
  add column description text,
  add column language text,
  add column footer text,
  add column questions jsonb not null default '[]',
  add column depth smallint check (depth >= 0);
comment on column public.pages.questions is 'Questions with their answers, as found on the page.';

alter table public.passages add column position integer not null default 0 check (position >= 0);

create table public.readiness_reports (
  id uuid primary key default gen_random_uuid(),
  brand_id uuid not null references public.brands (id) on delete cascade,
  crawl_id uuid not null,
  score numeric(5, 2) not null check (score between 0 and 100),
  band text not null check (band in ('critical', 'foundation', 'good', 'excellent')),
  checks jsonb not null check (jsonb_typeof(checks) = 'array'),
  rubric_version text not null,
  computed_at timestamptz not null default now(),
  unique (crawl_id),
  foreign key (brand_id, crawl_id) references public.crawls (brand_id, id) on delete cascade
);
comment on table public.readiness_reports is
  'A check of the site''s own pages. It is an estimate of readiness, not a measured result (BR-1).';
create index on public.readiness_reports (brand_id, computed_at desc);

call private.protect_brand_table('public.readiness_reports');
