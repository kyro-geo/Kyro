-- Share of Voice snapshots (FR-3.2, Algorithm 16, D-055):
-- - questions: how many distinct questions the n answers came from, so asking one question on
--   several engines does not narrow the band (D-044);
-- - engines: the engines whose answers the row counts, so weeks with different engines are never
--   compared (an engine down, or a plan change);
-- - left_out: questions the "all engines" row leaves out because an engine did not answer them,
--   so the pooled share always compares the same engines on the same questions;
-- - answered_through: the last answer counted, shown as "data as of";
-- - config_version and computed_at: with which rules and when the row was counted.

alter table public.sov_snapshots
  add column questions integer,
  add column engines text[],
  add column left_out integer not null default 0 check (left_out >= 0),
  add column answered_through timestamptz,
  add column config_version text,
  add column computed_at timestamptz not null default now();
update public.sov_snapshots set questions = n, config_version = 'before-2026-12-1',
  engines = case when engine is null then '{}' else array[engine] end,
  answered_through = computed_at
  where questions is null;
alter table public.sov_snapshots
  alter column questions set not null,
  alter column engines set not null,
  alter column answered_through set not null,
  alter column config_version set not null,
  add check (questions between 1 and n),
  add check (engine is null or engines = array[engine]);
comment on column public.sov_snapshots.questions is
  'Distinct questions behind the n answers: the n of the Wilson band (D-044, D-055).';
comment on column public.sov_snapshots.engine is 'Null for all engines of the week together.';
comment on column public.sov_snapshots.engines is 'The engines whose answers are counted.';
create index on public.sov_snapshots (brand_id, engine, week);

-- A new name or alias changes which stored answers name a competitor, so it goes through the API,
-- which counts them again. A rename through the customer's own rights would leave old counts.
revoke update (name, aliases) on public.competitors from kyro_user;
