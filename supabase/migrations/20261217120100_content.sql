-- Tasks shared by every module, evidence, and generated text. Kyro drafts; the user publishes
-- (BR-38), so nothing here records Kyro publishing anything.

create table public.tasks (
  id uuid primary key default gen_random_uuid(),
  brand_id uuid not null references public.brands (id) on delete cascade,
  module text not null
    check (module in ('improve_pages', 'blog_writer', 'page_builder', 'off_site')),
  source text not null check (source in (
    'keyword', 'prompt', 'claim', 'scan', 'fix_first', 'topic', 'citation_gap', 'user')),
  title text not null,
  target_url text,
  page_id uuid,
  prompt_id uuid,
  priority text not null check (priority in ('high', 'medium', 'low')),
  status text not null default 'open'
    check (status in ('open', 'in_progress', 'done', 'verified')),
  why jsonb not null default '[]' check (jsonb_typeof(why) = 'array'),
  dedupe_key text not null,
  dismissed_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  -- Without evidence a task is never above Medium (BR-35).
  check (priority <> 'high' or why <> '[]'),
  unique (brand_id, id),
  unique (brand_id, dedupe_key),
  foreign key (brand_id, page_id)
    references public.pages (brand_id, id) on delete set null (page_id),
  foreign key (brand_id, prompt_id)
    references public.prompts (brand_id, id) on delete set null (prompt_id)
);
comment on column public.tasks.why is '"Why this task": a list of evidence lines.';
create index on public.tasks (brand_id, status, priority);
create index on public.tasks (brand_id, page_id);
create index on public.tasks (brand_id, prompt_id);
create trigger set_updated_at before update on public.tasks
  for each row execute function private.set_updated_at();

create table public.task_events (
  id uuid primary key default gen_random_uuid(),
  brand_id uuid not null references public.brands (id) on delete cascade,
  task_id uuid not null,
  from_status text check (from_status in ('open', 'in_progress', 'done', 'verified')),
  to_status text not null check (to_status in ('open', 'in_progress', 'done', 'verified')),
  actor text not null check (actor in ('user', 'system')),
  detail jsonb not null default '{}',
  created_at timestamptz not null default now(),
  -- Only a later measurement verifies a task (BR-34).
  check (to_status <> 'verified' or actor = 'system'),
  foreign key (brand_id, task_id) references public.tasks (brand_id, id) on delete cascade
);
create index on public.task_events (brand_id, task_id, created_at);

-- What generated text may state as fact (BR-25).
create table public.evidence_items (
  id uuid primary key default gen_random_uuid(),
  brand_id uuid not null references public.brands (id) on delete cascade,
  source text not null check (source in ('crawled', 'user', 'external')),
  text text not null,
  passage_id uuid,
  url text,
  created_at timestamptz not null default now(),
  deleted_at timestamptz,
  -- A fact from a page says which page, even after the passage is gone.
  check (source = 'user' or url is not null),
  unique (brand_id, id),
  foreign key (brand_id, passage_id)
    references public.passages (brand_id, id) on delete set null (passage_id)
);
create index on public.evidence_items (brand_id) where deleted_at is null;
create index on public.evidence_items (brand_id, passage_id);

-- What the user exported, and when it was seen live.
create table public.change_sets (
  id uuid primary key default gen_random_uuid(),
  brand_id uuid not null references public.brands (id) on delete cascade,
  page_id uuid,
  export_kind text check (export_kind in ('copy', 'download', 'pull_request')),
  export_ref text,
  exported_at timestamptz,
  detected_live_at timestamptz,
  prompt_panel jsonb not null default '[]' check (jsonb_typeof(prompt_panel) = 'array'),
  created_at timestamptz not null default now(),
  check ((export_kind is null) = (exported_at is null)),
  unique (brand_id, id),
  foreign key (brand_id, page_id)
    references public.pages (brand_id, id) on delete set null (page_id)
);
comment on column public.change_sets.prompt_panel is
  'The questions, as they were at export, that measure this change.';
create index on public.change_sets (brand_id, created_at desc);
create index on public.change_sets (brand_id, page_id);

-- One generation, paid by one reservation in the credit ledger.
create table public.opt_jobs (
  id uuid primary key default gen_random_uuid(),
  brand_id uuid not null references public.brands (id) on delete cascade,
  task_id uuid,
  page_id uuid,
  type text not null references public.credit_costs (action),
  status text not null default 'queued'
    check (status in ('queued', 'running', 'succeeded', 'failed')),
  reservation_id uuid unique references public.credit_reservations (id) on delete set null,
  error_code text,
  correlation_id text,
  created_at timestamptz not null default now(),
  finished_at timestamptz,
  unique (brand_id, id),
  foreign key (brand_id, task_id)
    references public.tasks (brand_id, id) on delete set null (task_id),
  foreign key (brand_id, page_id)
    references public.pages (brand_id, id) on delete set null (page_id)
);
create index on public.opt_jobs (brand_id, created_at desc);
create index on public.opt_jobs (brand_id, task_id);
create index on public.opt_jobs (brand_id, page_id);

create table public.edits (
  id uuid primary key default gen_random_uuid(),
  brand_id uuid not null references public.brands (id) on delete cascade,
  job_id uuid not null,
  passage_id uuid,
  change_set_id uuid,
  original text not null,
  proposed text not null,
  evidence_refs uuid[] not null default '{}',
  verdict text not null check (verdict in ('accepted', 'placeholder', 'flagged', 'rejected')),
  reason text,
  decision text check (decision in ('accepted', 'rejected')),
  final_text text,
  decided_at timestamptz,
  created_at timestamptz not null default now(),
  -- The fact guard explains itself, and a rejected edit can never be accepted (D-014).
  check (verdict = 'accepted' or reason is not null),
  check (not (verdict = 'rejected' and decision is not distinct from 'accepted')),
  check ((decision is null) = (decided_at is null)),
  foreign key (brand_id, job_id) references public.opt_jobs (brand_id, id) on delete cascade,
  foreign key (brand_id, passage_id)
    references public.passages (brand_id, id) on delete set null (passage_id),
  foreign key (brand_id, change_set_id)
    references public.change_sets (brand_id, id) on delete set null (change_set_id)
);
create index on public.edits (brand_id, job_id);
create index on public.edits (brand_id, passage_id);
create index on public.edits (brand_id, change_set_id);

create table public.generated_content (
  id uuid primary key default gen_random_uuid(),
  brand_id uuid not null references public.brands (id) on delete cascade,
  job_id uuid not null,
  change_set_id uuid,
  kind text not null check (kind in ('rewrite', 'faq', 'json_ld', 'metadata', 'article', 'page')),
  version integer not null default 1 check (version > 0),
  body text not null,
  created_at timestamptz not null default now(),
  unique (job_id, kind, version),
  foreign key (brand_id, job_id) references public.opt_jobs (brand_id, id) on delete cascade,
  foreign key (brand_id, change_set_id)
    references public.change_sets (brand_id, id) on delete set null (change_set_id)
);
create index on public.generated_content (brand_id, job_id);
create index on public.generated_content (brand_id, change_set_id);

-- Off-Site drafts. The user posts, submits or sends them.
create table public.drafts (
  id uuid primary key default gen_random_uuid(),
  brand_id uuid not null references public.brands (id) on delete cascade,
  task_id uuid,
  kind text not null check (kind in ('reddit_reply', 'listing', 'review_request', 'outreach')),
  target text,
  language text not null default 'en' check (language in ('en', 'ur', 'ur-Latn')),
  body text not null,
  checks jsonb not null default '{}',
  status text not null default 'draft' check (status in ('draft', 'ready', 'used')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  foreign key (brand_id, task_id)
    references public.tasks (brand_id, id) on delete set null (task_id)
);
comment on column public.drafts.status is 'Used: the user says that they posted or sent it.';
create index on public.drafts (brand_id, created_at desc);
create index on public.drafts (brand_id, task_id);
create trigger set_updated_at before update on public.drafts
  for each row execute function private.set_updated_at();

create table public.article_drafts (
  id uuid primary key default gen_random_uuid(),
  brand_id uuid not null references public.brands (id) on delete cascade,
  task_id uuid,
  job_id uuid,
  mode text not null check (mode in ('generated', 'own')),
  language text not null default 'en' check (language in ('en', 'ur', 'ur-Latn')),
  title text not null default '',
  body text not null default '',
  seo jsonb not null default '{}',
  schema jsonb,
  version integer not null default 1 check (version > 0),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  foreign key (brand_id, task_id)
    references public.tasks (brand_id, id) on delete set null (task_id),
  foreign key (brand_id, job_id)
    references public.opt_jobs (brand_id, id) on delete set null (job_id)
);
create index on public.article_drafts (brand_id, updated_at desc);
create index on public.article_drafts (brand_id, task_id);
create index on public.article_drafts (brand_id, job_id);
create trigger set_updated_at before update on public.article_drafts
  for each row execute function private.set_updated_at();

-- A customer request may write only what a customer decides. Verdicts, verification, detection and
-- facts from pages are written by the server's jobs.

-- The restrictive policies below apply in addition to the one for the user's own brand.

call private.protect_brand_table('public.tasks', ', insert, update (status, dismissed_at)');
create function private.refuse_verified() returns trigger
language plpgsql set search_path = ''
as $$
begin
  raise exception 'only a measurement verifies a task' using errcode = 'insufficient_privilege';
end
$$;
create trigger insert_verified before insert on public.tasks
  for each row when (new.status = 'verified' and current_user = 'kyro_user')
  execute function private.refuse_verified();
create trigger update_verified before update on public.tasks
  for each row when (new.status = 'verified' and old.status <> 'verified'
                     and current_user = 'kyro_user')
  execute function private.refuse_verified();

call private.protect_brand_table('public.task_events', ', insert');
create policy only_user_actions on public.task_events as restrictive for insert to kyro_user
  with check (actor = 'user');

call private.protect_brand_table('public.evidence_items',
  ', insert (brand_id, source, text, url), update (deleted_at)');
-- To correct a fact, the user deletes it and adds another.
create policy only_user_facts on public.evidence_items as restrictive for insert to kyro_user
  with check (source = 'user');

call private.protect_brand_table('public.change_sets',
  ', insert (brand_id, page_id, export_kind, export_ref, exported_at, prompt_panel)'
  ', update (export_kind, export_ref, exported_at, prompt_panel)');
call private.protect_brand_table('public.opt_jobs');
call private.protect_brand_table('public.edits',
  ', update (decision, decided_at, final_text, change_set_id)');
call private.protect_brand_table('public.generated_content');
call private.protect_brand_table('public.drafts', ', insert, update, delete');
call private.protect_brand_table('public.article_drafts', ', insert, update, delete');
