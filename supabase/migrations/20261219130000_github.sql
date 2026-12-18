-- D-065: the GitHub App that opens pull requests with change sets. Kyro never merges and never
-- writes to a default branch; it keeps only which installation and repository a brand uses.

create table public.github_connections (
  brand_id uuid primary key references public.brands (id) on delete cascade,
  installation_id bigint not null check (installation_id > 0),
  -- "owner/name", chosen by the customer from the repositories the installation reaches.
  repository text check (repository is null or repository ~ '^[A-Za-z0-9-]{1,39}/[A-Za-z0-9._-]{1,100}$'),
  connected_at timestamptz not null default now()
);
call private.protect_brand_table('public.github_connections');

-- One table of single-use states for both Google and GitHub; a state works only where it began.
alter table public.oauth_states
  add column provider text not null default 'google' check (provider in ('google', 'github'));
