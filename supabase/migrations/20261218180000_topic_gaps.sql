-- Competitor topic gaps (FR-3.3, D-056): topics that tracked competitors' pages cover and the
-- brand's pages do not. Each count replaces the brand's previous rows; the statuses of the work
-- that follows live in `tasks`, matched by `dedupe_key`, so they outlive a recount.

create table public.topic_gaps (
  id uuid primary key default gen_random_uuid(),
  brand_id uuid not null references public.brands (id) on delete cascade,
  topic text not null check (char_length(topic) between 1 and 200),
  dedupe_key text not null,
  competitor_ids uuid[] not null check (cardinality(competitor_ids) > 0),
  page_ids uuid[] not null check (cardinality(page_ids) > 0),
  nearest_page_id uuid,
  similarity real check (similarity between -1 and 1),
  coverage text not null check (coverage in ('none', 'partial')),
  unique (brand_id, id),
  unique (brand_id, dedupe_key),
  foreign key (brand_id, nearest_page_id)
    references public.pages (brand_id, id) on delete set null (nearest_page_id)
);
comment on column public.topic_gaps.page_ids is
  'The competitor pages in the topic, nearest its centre first. The first one names the topic.';
comment on column public.topic_gaps.nearest_page_id is
  'The brand''s own page nearest the topic, shown as partial coverage above the threshold.';

-- The latest count for each brand: its date and why it may have no rows.
create table public.topic_gap_counts (
  brand_id uuid primary key references public.brands (id) on delete cascade,
  status text not null check (status in ('counted', 'too_few_pages')),
  own_pages integer not null check (own_pages >= 0),
  competitor_pages integer not null check (competitor_pages >= 0),
  config_version text not null,
  computed_at timestamptz not null default now()
);

call private.protect_brand_table('public.topic_gaps');
call private.protect_brand_table('public.topic_gap_counts');
