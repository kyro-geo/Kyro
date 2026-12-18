-- Competitors (FR-3.1, BR-6, D-054): where a tracked competitor came from, and the suggested names
-- the owner turned down, so they are not suggested again.

alter table public.competitors
  add column source text not null default 'user' check (source in ('user', 'suggested'));
comment on column public.competitors.source is
  'user: typed in the Add competitor box. suggested: accepted from the names that answers gave.';
-- The API always stores a name: without one, no answer can be found to name the competitor.
comment on column public.competitors.name is
  'The name looked for in answers, with the aliases and the domain (D-054).';
-- Adding, removing and adding again go through the API, which holds the plan's limit (BR-6). A
-- customer's own rights could pass it, so they keep only renaming.
revoke insert, delete, update (status) on public.competitors from kyro_user;

create table public.competitor_rejections (
  brand_id uuid not null references public.brands (id) on delete cascade,
  name_key text not null check (name_key ~ '\S' and char_length(name_key) <= 200),
  created_at timestamptz not null default now(),
  primary key (brand_id, name_key)
);
comment on table public.competitor_rejections is
  'Suggested names the owner rejected, folded as in kyro_api.text.fold.';
comment on column public.competitor_rejections.name_key is 'The name in folded form.';

call private.protect_brand_table('public.competitor_rejections');
