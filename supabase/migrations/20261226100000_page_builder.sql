-- Page Builder: templates, batches, rows and pages (FR-6.1 to FR-6.8, BR-8, BR-19, BR-34,
-- BR-41, BR-45, Algorithm 13, D-101).
--
-- A pattern is found from the tracked prompts each time the list is read; it is stored only when
-- the owner creates its template, as a shared task of module 'page_builder' (BR-34). Pages are
-- text that Kyro shows and exports: nothing here records Kyro publishing anything (BR-19).

create table public.pb_templates (
  id uuid primary key default gen_random_uuid(),
  brand_id uuid not null references public.brands (id) on delete cascade,
  task_id uuid not null unique,
  pattern text not null check (char_length(pattern) between 1 and 300),
  variables text[] not null check (cardinality(variables) between 1 and 2),
  location boolean not null default false,
  prompt_ids uuid[] not null default '{}' check (cardinality(prompt_ids) <= 100),
  -- The editable structure: title, sections and FAQ, with {{ variable }} placeholders.
  body jsonb not null check (jsonb_typeof(body) = 'object'),
  -- The slug of every page, with {variable} parts; the re-crawl matches pages by it (FR-6.8).
  slug_pattern text not null check (slug_pattern ~ '^[a-z0-9{}_-]{3,200}$'),
  hub_path text not null default '/' check (hub_path ~ '^/[A-Za-z0-9/_-]{0,200}$'),
  detected_pages integer not null default 0 check (detected_pages >= 0),
  detected_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (brand_id, id),
  foreign key (brand_id, task_id) references public.tasks (brand_id, id) on delete cascade
);
create trigger set_updated_at before update on public.pb_templates
  for each row execute function private.set_updated_at();

create table public.pb_batches (
  id uuid primary key default gen_random_uuid(),
  brand_id uuid not null references public.brands (id) on delete cascade,
  template_id uuid not null,
  status text not null default 'draft'
    check (status in ('draft', 'checking', 'checked', 'generating', 'generated', 'failed')),
  -- The thresholds the quality checks used, so a later change of configuration is visible.
  thresholds jsonb check (thresholds is null or jsonb_typeof(thresholds) = 'object'),
  checked_at timestamptz,
  job_id uuid unique,
  error_code text,
  exported_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (brand_id, id),
  foreign key (brand_id, template_id)
    references public.pb_templates (brand_id, id) on delete cascade,
  foreign key (brand_id, job_id) references public.opt_jobs (brand_id, id) on delete set null (job_id)
);
create index on public.pb_batches (brand_id, template_id, created_at desc);
create trigger set_updated_at before update on public.pb_batches
  for each row execute function private.set_updated_at();

-- Every row the owner supplied, with its validation, checked before any credit is used (FR-6.3).
create table public.pb_rows (
  id uuid primary key default gen_random_uuid(),
  brand_id uuid not null references public.brands (id) on delete cascade,
  batch_id uuid not null,
  position integer not null check (position between 1 and 500),
  -- Variable values, and the optional address and phone for LocalBusiness.
  data jsonb not null check (jsonb_typeof(data) = 'object'),
  facts text[] not null default '{}' check (cardinality(facts) <= 10),
  serves_place boolean,
  validation text not null check (validation in ('ok', 'rejected', 'duplicate')),
  reason text check (char_length(reason) <= 300),
  check ((validation = 'ok') = (reason is null)),
  unique (brand_id, id),
  unique (batch_id, position),
  foreign key (brand_id, batch_id) references public.pb_batches (brand_id, id) on delete cascade
);

-- One page per valid row. The checks run on the page before it is written (free) and again after;
-- `generated_at` is set only when the page is delivered and charged.
create table public.pb_pages (
  id uuid primary key default gen_random_uuid(),
  brand_id uuid not null references public.brands (id) on delete cascade,
  batch_id uuid not null,
  row_id uuid not null unique,
  slug text not null check (slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$' and char_length(slug) <= 200),
  title text not null default '' check (char_length(title) <= 300),
  description text not null default '' check (char_length(description) <= 500),
  opening text not null default '' check (char_length(opening) <= 2000),
  faq jsonb not null default '[]' check (jsonb_typeof(faq) = 'array'),
  -- The fact guard's verdict on each passage the model wrote, with its reasons.
  passages jsonb not null default '[]' check (jsonb_typeof(passages) = 'array'),
  -- Algorithm 13: similarity, unique share, unique facts and the flags they raised.
  checks jsonb not null default '{}' check (jsonb_typeof(checks) = 'object'),
  flagged boolean not null default false,
  generated_at timestamptz,
  live_page_id uuid,
  detected_at timestamptz,
  unique (brand_id, id),
  foreign key (brand_id, batch_id) references public.pb_batches (brand_id, id) on delete cascade,
  foreign key (brand_id, row_id) references public.pb_rows (brand_id, id) on delete cascade,
  foreign key (brand_id, live_page_id)
    references public.pages (brand_id, id) on delete set null (live_page_id)
);
create index on public.pb_pages (brand_id, batch_id);
create index on public.pb_pages (brand_id, slug);

-- The server writes after checking the plan (BR-46); a customer request only reads.
call private.protect_brand_table('public.pb_templates');
call private.protect_brand_table('public.pb_batches');
call private.protect_brand_table('public.pb_rows');
call private.protect_brand_table('public.pb_pages');
comment on table public.pb_templates is 'Page Builder templates (FR-6.2). Written by the server only.';
comment on table public.pb_batches is 'Page Builder batches (FR-6.3). Written by the server only.';
comment on table public.pb_rows is 'Page Builder rows and validation (FR-6.3). Server only.';
comment on table public.pb_pages is 'Page Builder pages and checks (FR-6.7). Server only.';
