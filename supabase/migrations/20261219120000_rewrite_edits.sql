-- Improve Pages generation: what each edit needs to be shown, decided and checked later
-- (FR-4.2, FR-4.8, FR-4.13, D-062).

alter table public.edits
  add column why text,
  -- The fact guard's account of the original's key points: kept, dropped, contradicted.
  add column key_points jsonb not null default '{}' check (jsonb_typeof(key_points) = 'object'),
  -- SHA-256 of the target passage's text when the edit was written: a later crawl that changes
  -- the passage makes the edit stale (stale-edit check, FR-4.13).
  add column source_hash text check (source_hash ~ '^[0-9a-f]{64}$'),
  add column guard_version text,
  -- The order the writer proposed them in, within one job.
  add column position smallint not null default 0 check (position >= 0);

-- One generation in flight per task: parallel requests cannot buy many model calls at once.
create unique index opt_jobs_one_in_flight on public.opt_jobs (task_id)
  where status in ('queued', 'running');

