-- Questions, engine answers, and the numbers calculated from them.
--
-- A probe run is one question asked to one engine. Its answer is either private to the brand, or
-- points to shared_answers, which holds no customer data (D-008).

-- Removing a competitor, or a smaller plan, keeps its Share of Voice history (as BR-52 does for
-- questions). Adding the same address again continues it.
alter table public.competitors
  add column status text not null default 'active'
    check (status in ('active', 'paused', 'removed'));
revoke update, delete on public.competitors from kyro_user;
grant update (name, aliases, status) on public.competitors to kyro_user;
-- The measurements belong to the address, so another address is another brand.
revoke update on public.brands from kyro_user;
grant update (name, category, city, country, aliases, status, archived_at)
  on public.brands to kyro_user;

create table public.engines (
  id text primary key,
  name text not null,
  enabled boolean not null default false,
  may_cache boolean not null default false
);
comment on column public.engines.enabled is
  'Off until the provider''s terms are checked and recorded (D-011).';
comment on column public.engines.may_cache is
  'Whether the provider''s terms allow an answer to serve several customers.';
insert into public.engines (id, name) values
  ('chatgpt', 'ChatGPT'), ('gemini', 'Gemini'), ('perplexity', 'Perplexity'), ('claude', 'Claude');

-- A date on which an engine's model changed, marked on charts (BR-23).
create table public.model_markers (
  engine text not null references public.engines (id),
  changed_on date not null,
  from_model text not null,
  to_model text not null,
  primary key (engine, changed_on, to_model)
);

create table public.prompts (
  id uuid primary key default gen_random_uuid(),
  brand_id uuid not null references public.brands (id) on delete cascade,
  text text not null check (char_length(text) between 1 and 1000),
  normalized_text text not null,
  topic text,
  funnel_stage text check (funnel_stage in ('awareness', 'consideration', 'decision')),
  persona text,
  language text not null default 'en' check (language in ('en', 'ur', 'ur-Latn')),
  is_branded boolean not null,
  source text not null check (source in ('suggested', 'user')),
  pinned boolean not null default false,
  status text not null default 'suggested'
    check (status in ('suggested', 'active', 'paused', 'removed')),
  pause_reason text check (pause_reason in ('user', 'plan_limit')),
  activated_at timestamptz,
  created_at timestamptz not null default now(),
  check ((status = 'paused') = (pause_reason is not null)),
  check (status <> 'active' or activated_at is not null),
  unique (brand_id, id)
);
comment on column public.prompts.is_branded is
  'Names the brand: never shared (BR-5) and left out of Share of Voice (D-009).';
comment on column public.prompts.status is
  'Only active questions are asked and count towards the limit. A removed one keeps its history.';
comment on column public.prompts.activated_at is
  'A question enters the score after its first full week (BR-22).';
create unique index prompts_one_per_text on public.prompts (brand_id, normalized_text)
  where status <> 'removed';

-- Old answers must not appear under a question that was never asked. The server may find later that
-- a question names the brand, for example after the owner adds an alias.
create function private.keep_asked_question() returns trigger
language plpgsql set search_path = ''
as $$
begin
  raise exception 'question % has been asked; add a new one instead', old.id
    using errcode = 'restrict_violation';
end
$$;
create trigger keep_asked_question before update on public.prompts
  for each row when (old.activated_at is not null and
    ((new.text, new.normalized_text, new.language, new.activated_at)
     is distinct from (old.text, old.normalized_text, old.language, old.activated_at)
     or new.is_branded <> old.is_branded and (old.is_branded or current_user = 'kyro_user')))
  execute function private.keep_asked_question();

create table public.spot_checks (
  id uuid primary key default gen_random_uuid(),
  brand_id uuid not null references public.brands (id) on delete cascade,
  prompt_ids uuid[] not null check (cardinality(prompt_ids) between 1 and 5),
  engines text[] not null check (cardinality(engines) > 0),
  idempotency_key text not null,
  created_at timestamptz not null default now(),
  unique (brand_id, idempotency_key),
  unique (brand_id, id)
);
create index on public.spot_checks (brand_id, created_at desc);

-- Answers to general questions, used for every brand that asks the same one in the same market.
-- No column may identify a customer or a brand (BR-5, NFR-10).
create table public.shared_answers (
  id uuid primary key default gen_random_uuid(),
  normalized_text text not null,
  engine text not null references public.engines (id),
  model_id text not null,
  country text not null default '',
  city text not null default '',
  language text not null,
  week date not null check (extract(isodow from week) = 1),
  run_no smallint not null check (run_no > 0),
  answer_text text not null check (answer_text ~ '\S'),
  raw jsonb not null,
  answered_at timestamptz not null,
  unique (id, engine, model_id),
  unique (normalized_text, engine, model_id, country, city, language, week, run_no)
);
comment on column public.shared_answers.week is 'Monday of the ISO week in UTC.';

create function private.check_engine_may_cache() returns trigger
language plpgsql set search_path = ''
as $$
begin
  if not (select may_cache from public.engines where id = new.engine) then
    raise exception 'answers of % may not be shared', new.engine using errcode = 'check_violation';
  end if;
  return new;
end
$$;
create trigger check_engine_may_cache before insert on public.shared_answers
  for each row execute function private.check_engine_may_cache();

create table public.probe_runs (
  id uuid primary key default gen_random_uuid(),
  brand_id uuid not null references public.brands (id) on delete cascade,
  prompt_id uuid not null,
  engine text not null references public.engines (id),
  week date not null check (extract(isodow from week) = 1),
  run_no smallint not null default 1 check (run_no > 0),
  spot_check_id uuid,
  status text not null default 'queued'
    check (status in ('queued', 'running', 'succeeded', 'failed')),
  attempts smallint not null default 0 check (attempts >= 0),
  error_code text,
  model_id text,
  shared_answer_id uuid,
  answer_text text check (answer_text ~ '\S'),
  raw jsonb,
  correlation_id text,
  created_at timestamptz not null default now(),
  answered_at timestamptz,
  -- An answer is stored once: here, or in shared_answers.
  check (shared_answer_id is null or (answer_text is null and raw is null)),
  -- A failed run never looks like an answer that does not name the brand (NFR-6).
  check ((status = 'succeeded')
         = (model_id is not null and answered_at is not null
            and (shared_answer_id is not null or answer_text is not null))),
  check (status = 'succeeded' or (shared_answer_id is null and answer_text is null)),
  -- A spot-check always asks again (D-008).
  check (spot_check_id is null or shared_answer_id is null),
  -- A retried job finds its row instead of asking twice.
  unique nulls not distinct (prompt_id, engine, week, run_no, spot_check_id),
  -- One answer counts once.
  unique (prompt_id, shared_answer_id),
  unique (brand_id, id),
  foreign key (shared_answer_id, engine, model_id)
    references public.shared_answers (id, engine, model_id),
  foreign key (brand_id, prompt_id) references public.prompts (brand_id, id) on delete cascade,
  foreign key (brand_id, spot_check_id)
    references public.spot_checks (brand_id, id) on delete cascade
);
comment on column public.probe_runs.week is 'Monday of the ISO week in the user''s time zone.';
comment on column public.probe_runs.model_id is 'The exact model that answered.';
create index on public.probe_runs (brand_id, engine, week);
create index on public.probe_runs (shared_answer_id);
create index on public.probe_runs (brand_id, spot_check_id);
create index on public.probe_runs (created_at) where status in ('queued', 'running');

-- The job that looks up the answer also matches the market, because it normalizes place names.
-- The weeks may differ by one: here it is the user's week, there the UTC week.
create function private.check_shared_answer() returns trigger
language plpgsql set search_path = ''
as $$
begin
  if not exists (
    select from public.prompts p
    join public.shared_answers s on s.id = new.shared_answer_id
      and s.normalized_text = p.normalized_text and s.language = p.language
      and s.run_no = new.run_no and abs(s.week - new.week) <= 7
    join public.engines e on e.id = s.engine and e.may_cache
    where p.id = new.prompt_id and not p.is_branded
  ) then
    raise exception 'shared answer % does not answer question %',
      new.shared_answer_id, new.prompt_id using errcode = 'check_violation';
  end if;
  return new;
end
$$;
create trigger check_shared_answer
  before insert or update of shared_answer_id, prompt_id on public.probe_runs
  for each row when (new.shared_answer_id is not null)
  execute function private.check_shared_answer();

create table public.mentions (
  id uuid primary key default gen_random_uuid(),
  brand_id uuid not null references public.brands (id) on delete cascade,
  run_id uuid not null,
  name text not null,
  is_own boolean not null default false,
  competitor_id uuid,
  rank smallint check (rank > 0),
  sentiment text check (sentiment in ('promoted', 'neutral', 'caveated', 'negative')),
  check (not (is_own and competitor_id is not null)),
  unique (run_id, name),
  foreign key (brand_id, run_id) references public.probe_runs (brand_id, id) on delete cascade,
  foreign key (brand_id, competitor_id)
    references public.competitors (brand_id, id) on delete set null (competitor_id)
);
comment on column public.mentions.competitor_id is 'Null for a business that is not tracked.';
create index on public.mentions (brand_id, competitor_id);

create table public.citations (
  id uuid primary key default gen_random_uuid(),
  brand_id uuid not null references public.brands (id) on delete cascade,
  run_id uuid not null,
  position smallint not null check (position > 0),
  url text not null,
  title text,
  domain text not null,
  is_own boolean not null default false,
  unique (run_id, position),
  foreign key (brand_id, run_id) references public.probe_runs (brand_id, id) on delete cascade
);
create index on public.citations (brand_id, domain);

create table public.claims (
  id uuid primary key default gen_random_uuid(),
  brand_id uuid not null references public.brands (id) on delete cascade,
  run_id uuid not null,
  claim_text text not null,
  type text not null,
  verdict text check (verdict in ('supported', 'contradicted', 'unverifiable')),
  evidence_passage_id uuid,
  evidence_quote text,
  judge_model_id text,
  judged_at timestamptz,
  -- A verdict on the facts quotes its evidence (Algorithm 7).
  check (verdict is null or verdict = 'unverifiable' or evidence_quote is not null),
  check ((verdict is null) = (judged_at is null)),
  unique (run_id, claim_text),
  foreign key (brand_id, run_id) references public.probe_runs (brand_id, id) on delete cascade,
  foreign key (brand_id, evidence_passage_id)
    references public.passages (brand_id, id) on delete set null (evidence_passage_id)
);
comment on column public.claims.verdict is 'Null until judged. An automated judgment (BR-26).';
create index on public.claims (brand_id, verdict);
create index on public.claims (evidence_passage_id);

-- Weekly snapshots. A null score means "not measured yet", never zero (BR-42).
create table public.scores (
  id uuid primary key default gen_random_uuid(),
  brand_id uuid not null references public.brands (id) on delete cascade,
  engine text references public.engines (id),
  week date not null check (extract(isodow from week) = 1),
  measured numeric(5, 2) check (measured between 0 and 100),
  readiness numeric(5, 2) check (readiness between 0 and 100),
  google numeric(5, 2) check (google between 0 and 100),
  cvi numeric(5, 2) check (cvi between 0 and 100),
  ci_low numeric(5, 2) check (ci_low between 0 and 100),
  ci_high numeric(5, 2) check (ci_high between 0 and 100),
  runs integer not null default 0 check (runs >= 0),
  mentions integer not null default 0,
  model_id text,
  config_version text not null,
  computed_at timestamptz not null default now(),
  check (mentions between 0 and runs),
  check (ci_low <= ci_high),
  -- A measured number needs answers and shows its band.
  check (measured is null or (runs > 0 and ci_low is not null and ci_high is not null)),
  unique nulls not distinct (brand_id, engine, week)
);
comment on column public.scores.engine is 'Null for all tracked engines together.';
comment on column public.scores.config_version is 'The weights used (BR-1 allows changing them).';

create table public.sov_snapshots (
  id uuid primary key default gen_random_uuid(),
  brand_id uuid not null references public.brands (id) on delete cascade,
  competitor_id uuid,
  engine text references public.engines (id),
  week date not null check (extract(isodow from week) = 1),
  k integer not null,
  n integer not null check (n > 0),
  check (k between 0 and n),
  unique nulls not distinct (brand_id, competitor_id, engine, week),
  foreign key (brand_id, competitor_id)
    references public.competitors (brand_id, id) on delete cascade
);
comment on table public.sov_snapshots is
  'Answers that name the business (k) out of answers to non-branded questions (n), D-009.';
comment on column public.sov_snapshots.competitor_id is 'Null for the brand itself.';

-- Access ------------------------------------------------------------------------------------

call private.protect_brand_table('public.prompts', ', insert, update');
call private.protect_brand_table('public.spot_checks');
call private.protect_brand_table('public.probe_runs');
call private.protect_brand_table('public.mentions');
call private.protect_brand_table('public.citations');
call private.protect_brand_table('public.claims');
call private.protect_brand_table('public.scores');
call private.protect_brand_table('public.sov_snapshots');

-- An answer is visible to the customers whose runs use it. The policy of probe_runs applies to
-- the inner query, so it only finds the user's own runs.
alter table public.shared_answers enable row level security;
create policy used_by_own_run on public.shared_answers for select to kyro_user
  using (exists (select from public.probe_runs r where r.shared_answer_id = shared_answers.id));
grant select on public.shared_answers to kyro_user;

alter table public.engines enable row level security;
create policy everyone on public.engines for select to kyro_user using (true);
grant select on public.engines to kyro_user;
alter table public.model_markers enable row level security;
create policy everyone on public.model_markers for select to kyro_user using (true);
grant select on public.model_markers to kyro_user;
