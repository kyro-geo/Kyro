-- Setup (FR-2.1, FR-2.14, D-116): the "Advanced details" the owner may fill in, and where the setup
-- of a brand stands after its first measurement has started.

alter table public.brands
  add column services text[] not null default '{}' check (cardinality(services) <= 10),
  add column customers text check (char_length(customers) between 1 and 200),
  add column founded_year smallint check (founded_year between 1000 and 2100),
  add column known_competitors text[] not null default '{}'
    check (cardinality(known_competitors) <= 10),
  add column setup_finished_at timestamptz;
comment on column public.brands.known_competitors is
  'Names the owner typed in setup. They are offered in the competitor step, never tracked by themselves.';
comment on column public.brands.setup_finished_at is
  'When the owner finished the last step. Until then the setup continues where it was left.';
grant update (services, customers, founded_year, known_competitors, setup_finished_at)
  on public.brands to kyro_user;

-- Brands from before these steps existed have nothing left to finish.
update public.brands set setup_finished_at = now() where status <> 'setup';
