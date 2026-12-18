-- D-052: the daily Google import tries each connection at most once an hour after a failure.
alter table public.google_connections add column last_attempt_at timestamptz;
comment on column public.google_connections.last_attempt_at is
  'When the import last started, whether or not it succeeded (D-052).';
create index on public.google_connections (status, last_import_at);
