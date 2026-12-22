-- Blog Writer: the brief, the article draft and its versions, and what happened after export
-- (FR-5.1 to FR-5.6, BR-7, BR-12, BR-19, BR-25, BR-34, BR-45, D-086).
--
-- The article is Markdown text, stored and shown as text. Kyro never publishes it (BR-19): the
-- columns below record what the owner did (copied, downloaded, opened a pull request) and what
-- the crawler later saw.

-- What the owner chose in the brief, for the job that writes the article. Read by the worker only.
alter table public.opt_jobs
  add column brief jsonb check (brief is null or jsonb_typeof(brief) = 'object');

alter table public.article_drafts
  add constraint article_drafts_brand_id_id_key unique (brand_id, id),
  add column topic text not null default '' check (char_length(topic) <= 300),
  add column format text not null default 'how_to'
    check (format in ('how_to', 'listicle', 'comparison', 'guide')),
  add column city text check (char_length(city) <= 100),
  -- The tracked questions that later decide Verified or "No visible change yet" (FR-5.6).
  add column prompt_ids uuid[] not null default '{}' check (cardinality(prompt_ids) <= 10),
  -- SHA-256 of the live evidence the generation saw: a change shows "Evidence changed,
  -- regenerate" (FR-5.3). Null for Write my own.
  add column evidence_hash text check (evidence_hash ~ '^[0-9a-f]{64}$'),
  -- The fact guard's verdict on every passage the model wrote, including rejected ones that were
  -- left out of the article, with their reasons (FR-5.3 Checks).
  add column passages jsonb not null default '[]' check (jsonb_typeof(passages) = 'array'),
  add column guard_version text,
  -- The owner discarded the draft: its text is cleared and, if nothing was exported, the
  -- credits are refunded (BR-12, D-086).
  add column discarded_at timestamptz,
  add column export_kind text check (export_kind in ('copy', 'download', 'pull_request')),
  add column export_ref text check (char_length(export_ref) <= 500),
  add column exported_at timestamptz,
  -- The page where the crawler found the article, or the URL the owner pasted (FR-5.6).
  add column live_page_id uuid,
  add column live_url text check (char_length(live_url) <= 2048),
  add column detected_at timestamptz,
  add column confirmed_at timestamptz,
  add check ((export_kind is null) = (exported_at is null)),
  add check (confirmed_at is null or detected_at is not null),
  add foreign key (brand_id, live_page_id)
    references public.pages (brand_id, id) on delete set null (live_page_id);

-- One draft in use per task: "Open" when a draft exists (FR-5.1).
create unique index article_drafts_one_per_task on public.article_drafts (task_id)
  where task_id is not null and discarded_at is null;

-- Version history: every generation, refresh, save and restore is a new row, never an update
-- (FR-5.3). Restoring copies an old row into a new version.
create table public.article_versions (
  id uuid primary key default gen_random_uuid(),
  brand_id uuid not null references public.brands (id) on delete cascade,
  draft_id uuid not null,
  version integer not null check (version > 0),
  label text not null
    check (label in ('generated', 'refreshed', 'started', 'saved', 'restored', 'metadata')),
  title text not null default '',
  body text not null default '',
  seo jsonb not null default '{}' check (jsonb_typeof(seo) = 'object'),
  created_at timestamptz not null default now(),
  unique (draft_id, version),
  foreign key (brand_id, draft_id)
    references public.article_drafts (brand_id, id) on delete cascade
);
create index on public.article_versions (brand_id, draft_id);

-- The server writes drafts after checking the plan (BR-46); a customer request only reads them.
revoke insert, update, delete on public.article_drafts from kyro_user;
call private.protect_brand_table('public.article_versions');
