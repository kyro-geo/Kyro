-- Sign-up (FR-10.1, BR-51, D-113): the full name and the accepted terms come with the sign-up, and
-- one website gets one free scan.

-- When an account accepted the Terms and the Privacy Policy, and which version. Only the server
-- writes here, so a customer cannot change the record.
create table public.terms_acceptances (
  user_id uuid not null references public.profiles (id) on delete cascade,
  terms_version text not null check (terms_version ~ '^\d{4}-\d{2}-\d{2}$'),
  accepted_at timestamptz not null default now(),
  primary key (user_id, terms_version)
);
alter table public.terms_acceptances enable row level security;
create policy own_rows on public.terms_acceptances for select to kyro_user
  using (user_id = (select auth.uid()));
grant select on public.terms_acceptances to kyro_user;

-- The sign-in service stores what the sign-up form sent in raw_user_meta_data. The person can write
-- anything there, so nothing in it may stop a sign-up: a wrong value is left out.
create or replace function private.create_profile() returns trigger
language plpgsql security definer set search_path = ''
as $$
declare
  typed text := nullif(btrim(left(regexp_replace(
    coalesce(new.raw_user_meta_data ->> 'full_name', ''), '[[:cntrl:]]', '', 'g'), 200)), '');
  version text := new.raw_user_meta_data ->> 'terms_version';
begin
  insert into public.profiles (id, display_name) values (new.id, typed);
  if version ~ '^\d{4}-\d{2}-\d{2}$' then
    insert into public.terms_acceptances (user_id, terms_version) values (new.id, version);
  end if;
  return new;
end
$$;

-- Accounts that signed up with the new form before this migration.
insert into public.terms_acceptances (user_id, terms_version, accepted_at)
  select p.id, u.raw_user_meta_data ->> 'terms_version', p.created_at
  from public.profiles p join auth.users u on u.id = p.id
  where u.raw_user_meta_data ->> 'terms_version' ~ '^\d{4}-\d{2}-\d{2}$'
on conflict do nothing;
update public.profiles p
  set display_name = nullif(btrim(left(regexp_replace(
    u.raw_user_meta_data ->> 'full_name', '[[:cntrl:]]', '', 'g'), 200)), '')
  from auth.users u
  where u.id = p.id and p.display_name is null and u.raw_user_meta_data ? 'full_name';

-- Every website that was scanned before this rule had its free scan. Hashes only, as for trials.
insert into public.one_time_claims (kind, value_hash)
  select 'free_scan_domain', encode(sha256(convert_to(b.domain, 'UTF8')), 'hex')
  from public.brands b
  union
  select 'free_scan_domain', c.value_hash from public.one_time_claims c
  where c.kind = 'trial_domain'
on conflict do nothing;
