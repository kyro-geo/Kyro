-- Share of Voice snapshots (FR-3.2, Algorithm 16, D-055): how many distinct questions the n answers
-- came from, so the band is not narrowed by asking one question on several engines (D-044), and
-- when and with which rules each row was counted, for "data as of".

alter table public.sov_snapshots
  add column questions integer,
  add column config_version text,
  add column computed_at timestamptz not null default now();
update public.sov_snapshots set questions = n, config_version = 'before-2026-12-1'
  where questions is null;
alter table public.sov_snapshots
  alter column questions set not null,
  alter column config_version set not null,
  add check (questions between 1 and n);
comment on column public.sov_snapshots.questions is
  'Distinct questions behind the n answers: the n of the Wilson band (D-044, D-055).';
comment on column public.sov_snapshots.engine is 'Null for all engines of the week together.';
create index on public.sov_snapshots (brand_id, engine, week);
