-- FAQ pairs proposed with a rewrite (FR-4.3, D-067). An FAQ is an edit with no original text:
-- `question` is its question, `final_text` (or `proposed`) its answer, and `answers` the lost
-- question from the context pack that it answers. Both texts pass the fact guard.

alter table public.edits
  add column kind text not null default 'passage' check (kind in ('passage', 'faq')),
  add column question text check (length(question) between 1 and 1000),  -- Masked text grows.
  add column answers text check (length(answers) between 1 and 500),
  add check ((kind = 'faq') = (question is not null)),
  add check (kind = 'passage' or original = ''),
  add check (kind = 'faq' or answers is null);

comment on column public.edits.kind is
  'passage: replaces text of the target passage; faq: a new question and answer pair.';
comment on column public.edits.answers is
  'For an FAQ: the question from the context pack that it answers, shown as its label. Null on an FAQ the guard rejected for answering none of them.';
