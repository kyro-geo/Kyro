-- Improve Pages, stages 1 to 4 (FR-4.1, FR-4.10, Algorithms 8, 9 and 12, D-058): what kind of
-- work a task is, which passage it targets, and the best page for every tracked question.

alter table public.tasks
  add column kind text check (kind in (
    'technical', 'structural', 'rewrite', 'content_gap', 'claim', 'topic')),
  add column passage_id uuid,
  add foreign key (brand_id, passage_id)
    references public.passages (brand_id, id) on delete set null (passage_id);
comment on column public.tasks.kind is
  'Technical fix, structural add, passage rewrite, new content, contradicted claim or topic gap.';
create index on public.tasks (brand_id, passage_id);

-- The brand's best passage for each question, counted from stored vectors after every crawl and
-- measurement. A routed lost question uses it to open the right page (Algorithm 12).
create table public.prompt_coverage (
  brand_id uuid not null references public.brands (id) on delete cascade,
  prompt_id uuid not null,
  page_id uuid,
  passage_id uuid,
  similarity real not null check (similarity between -1 and 1),
  competitor_similarity real check (competitor_similarity between -1 and 1),
  lost boolean not null,
  computed_at timestamptz not null default now(),
  primary key (brand_id, prompt_id),
  foreign key (brand_id, prompt_id) references public.prompts (brand_id, id) on delete cascade,
  foreign key (brand_id, page_id) references public.pages (brand_id, id) on delete set null (page_id),
  foreign key (brand_id, passage_id)
    references public.passages (brand_id, id) on delete set null (passage_id)
);
comment on column public.prompt_coverage.lost is
  'The latest answer of every engine left the brand out.';

-- When each brand was last diagnosed, so that new answers are diagnosed once.
create table public.diagnosis_runs (
  brand_id uuid primary key references public.brands (id) on delete cascade,
  crawl_id uuid,
  lost_prompts integer not null check (lost_prompts >= 0),
  tasks integer not null check (tasks >= 0),
  config_version text not null,
  computed_at timestamptz not null default now(),
  foreign key (brand_id, crawl_id) references public.crawls (brand_id, id) on delete set null (crawl_id)
);

call private.protect_brand_table('public.prompt_coverage');
call private.protect_brand_table('public.diagnosis_runs');
