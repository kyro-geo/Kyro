-- Off-Site (Phase 11, D-090): actions on Reddit threads and review platforms are shared tasks,
-- like citation gaps. Kyro never posts, submits or sends anything (BR-15, BR-38).
alter table public.tasks drop constraint tasks_source_check;
alter table public.tasks add constraint tasks_source_check check (source in (
  'keyword', 'prompt', 'claim', 'scan', 'fix_first', 'topic', 'citation_gap', 'user',
  'reddit_thread', 'review'));
