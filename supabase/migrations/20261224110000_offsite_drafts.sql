-- Off-Site drafts (FR-7.4, API-37, D-090). The server writes them after the entitlement service
-- counts the draft against the plan (BR-46); a customer request only reads them. The same draft
-- asked for again in a cycle is found by its key and not counted twice.
alter table public.drafts
  add column source_key text not null,
  add column input_hash text not null,
  add column period_start date not null,
  add column paste text check (paste is null or length(paste) <= 2000),
  add column context jsonb not null default '{}' check (jsonb_typeof(context) = 'object'),
  add constraint drafts_body_length check (length(body) <= 4000),
  add constraint drafts_brand_id_id_key unique (brand_id, id);
comment on column public.drafts.source_key is 'The gap''s domain, the thread''s path or the review platform.';
comment on column public.drafts.context is 'What the checks need again: the questions of the target.';
create unique index drafts_once_per_cycle
  on public.drafts (brand_id, kind, source_key, language, input_hash, period_start);
revoke insert, update, delete on public.drafts from kyro_user;
