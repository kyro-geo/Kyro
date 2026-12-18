-- The evidence store (FR-4.12, BR-25, D-059): facts read from the brand's pages, facts the owner
-- adds, and external facts with their address. Generated text may state only what is here or on
-- the page it rewrites.

alter table public.evidence_items
  add column text_key text,
  add column gone_at timestamptz;
comment on column public.evidence_items.text_key is
  'The text folded to letters and digits: one fact is stored once per brand, deleted or not, so a '
  'fact the owner deleted never comes back with the next crawl.';
comment on column public.evidence_items.gone_at is
  'A fact read from a page that the latest crawl no longer found. Not used until found again.';
create unique index evidence_items_one_per_text on public.evidence_items (brand_id, text_key)
  where text_key is not null;

-- The owner adds their own facts and external facts; only the server reads facts from pages.
drop policy only_user_facts on public.evidence_items;
create policy only_user_facts on public.evidence_items as restrictive for insert to kyro_user
  with check (source in ('user', 'external'));
-- An external fact names the page it comes from.
alter table public.evidence_items
  add constraint external_facts_are_web_addresses
  check (source <> 'external' or url ~ '^https?://');
grant insert (text_key) on public.evidence_items to kyro_user;
