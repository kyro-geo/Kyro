-- Results: held-out assignment and weekly verdicts (FR-8.8, Algorithm 10, BR-34, BR-36, D-070,
-- D-071).
--
-- holdout_groups: when a change set is made, the questions of its page (role changed) and of up
-- to three similar pages left unchanged (role held_out) are frozen here. prompt_coverage is
-- counted again after every diagnosis, so the groups are copied, not referenced.
--
-- verdicts: one row per change set and ended week, written by the weekly job. The counts are the
-- pooled first runs behind the verdict, so every number on the Results screen traces to stored
-- answers (BR-42).

create table public.holdout_groups (
  id uuid primary key default gen_random_uuid(),
  brand_id uuid not null references public.brands (id) on delete cascade,
  change_set_id uuid not null,
  page_id uuid,
  role text not null check (role in ('changed', 'held_out')),
  prompt_ids uuid[] not null check (cardinality(prompt_ids) <= 200),
  similarity real check (similarity between -1 and 1),
  created_at timestamptz not null default now(),
  foreign key (brand_id, change_set_id)
    references public.change_sets (brand_id, id) on delete cascade,
  foreign key (brand_id, page_id) references public.pages (brand_id, id) on delete set null (page_id)
);
comment on table public.holdout_groups is
  'Changed and held-out questions of a change set, frozen when it is made (FR-8.8, D-071).';
create unique index holdout_groups_one_changed on public.holdout_groups (change_set_id)
  where role = 'changed';
create unique index on public.holdout_groups (change_set_id, page_id);
create index on public.holdout_groups (brand_id, page_id);
call private.protect_brand_table('public.holdout_groups');

create table public.verdicts (
  id uuid primary key default gen_random_uuid(),
  brand_id uuid not null references public.brands (id) on delete cascade,
  change_set_id uuid not null,
  week date not null check (extract(isodow from week) = 1),
  snapshots integer not null check (snapshots >= 0),
  tests integer not null check (tests >= 1),
  evidence text not null check (evidence in ('held_out', 'before_after')),
  verdict text not null check (verdict in (
    'too_early', 'helped', 'unclear', 'lower', 'no_visible_change', 'higher_after',
    'lower_after')),
  -- ended_early: a later exported change on the same page ended the test before 3 snapshots.
  reason text check (reason in ('few_snapshots', 'few_questions', 'no_spread',
    'own_rate_opposite', 'ended_early')),
  changed_questions integer not null check (changed_questions >= 0),
  changed_before_k integer not null,
  changed_before_n integer not null,
  changed_after_k integer not null,
  changed_after_n integer not null,
  held_questions integer,
  held_before_k integer,
  held_before_n integer,
  held_after_k integer,
  held_after_n integer,
  net double precision,
  ci_low double precision,
  ci_high double precision,
  level double precision not null check (level > 0 and level < 1),
  engines text[] not null,
  model_changed boolean not null,
  method text not null,
  computed_at timestamptz not null default now(),
  unique (change_set_id, week),
  check (changed_before_k between 0 and changed_before_n),
  check (changed_after_k between 0 and changed_after_n),
  check ((evidence = 'held_out') = (held_questions is not null)),
  check (held_questions is null or (held_before_k between 0 and held_before_n
    and held_after_k between 0 and held_after_n)),
  -- Helped and Lower only from a held-out comparison with a band (BR-36).
  check (verdict not in ('helped', 'lower') or (evidence = 'held_out' and ci_low is not null)),
  check (verdict not in ('higher_after', 'lower_after', 'no_visible_change')
    or evidence = 'before_after'),
  check ((ci_low is null) = (ci_high is null)),
  foreign key (brand_id, change_set_id)
    references public.change_sets (brand_id, id) on delete cascade
);
comment on table public.verdicts is
  'Weekly held-out verdict of a change set (Algorithm 10 as changed by D-070).';
comment on column public.verdicts.week is 'The last ended week counted.';
comment on column public.verdicts.tests is 'Changes of the brand under test that week (Bonferroni).';
create index on public.verdicts (brand_id, change_set_id, week desc);
call private.protect_brand_table('public.verdicts');

-- Results is a Starter feature: a locked page on Free (FR-10.x lock states, prototype S-16).
update public.plans set features = features || jsonb_build_object('results', id <> 'free');
