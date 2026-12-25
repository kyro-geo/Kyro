-- Made-up results for the browser test. Never used anywhere else.
\set ON_ERROR_STOP on
begin;
select b.id as brand from brands b join auth.users u on u.id = b.user_id where u.email = :'email' \gset
-- Measured on Free, which has 10 questions; the trial had chosen 15.
update prompts set status = 'removed' where id in (select id from prompts where brand_id = :'brand'
  and status = 'suggested' order by created_at, id offset 10);
update prompts set status = 'active', activated_at = now() where brand_id = :'brand' and status = 'suggested';
update brands set status = 'active' where id = :'brand';
-- The 14-day trial that the first brand started is over: this account is on Free (BR-48).
update subscriptions set status = 'ended' where status = 'trialing'
  and user_id = (select user_id from brands where id = :'brand');
insert into crawls (brand_id, trigger, status, page_limit, started_at, finished_at, robots_reachable)
  values (:'brand', 'manual', 'succeeded', 10, now(), now(), true) returning id as crawl \gset
insert into readiness_reports (brand_id, crawl_id, score, band, rubric_version, checks) values
  (:'brand', :'crawl', 52, 'foundation', 'test', '[
    {"id": "word_count", "category": "content", "label": "Enough text", "points": 20, "max_points": 25, "detail": "6 of 8 pages with at least 150 words."},
    {"id": "relevance", "category": "relevance", "label": "Pages answer your questions", "points": 10, "max_points": 25, "detail": "4 of 10 questions have a closely related passage on the pages read."},
    {"id": "name_on_home", "category": "entity", "label": "Name on the home page", "points": 14, "max_points": 20, "detail": "The title or main heading names the business."},
    {"id": "faq", "category": "faq", "label": "Questions and answers", "points": 0, "max_points": 15, "detail": "No questions with answers were found on the pages read."},
    {"id": "structured_data", "category": "access", "label": "Structured data", "points": 8, "max_points": 15, "detail": "Found, without an address."},
    {"id": "llms_txt", "category": "access", "label": "llms.txt", "points": 0, "max_points": 0, "detail": "Not scored."}]');
insert into probe_runs (brand_id, prompt_id, engine, week, status, answer_text, raw, model_id, answered_at,
                        parsed_at, parser_version)
  select :'brand', id, 'chatgpt', date_trunc('week', now())::date, 'succeeded',
    E'Two clinics stand out:\n1. Smile Studio (made up)\n2. Example Dental <script>alert(1)</script>',
    '{}', 'test-model', now(), now(), 'test'
  from prompts where brand_id = :'brand' and status = 'active';
-- One question without a usable answer: the last one, so the test always opens a question with one.
update probe_runs set status = 'failed', error_code = 'provider_timeout', answer_text = null, raw = null,
    model_id = null, answered_at = null, parsed_at = null, parser_version = null
  where id = (select r.id from probe_runs r join prompts p on p.id = r.prompt_id
              where r.brand_id = :'brand' order by p.created_at desc, p.id desc limit 1);
insert into mentions (brand_id, run_id, name, is_own, rank)
  select brand_id, id, 'Smile Studio', false, 1 from probe_runs where brand_id = :'brand' and status = 'succeeded';
insert into mentions (brand_id, run_id, name, is_own, rank, sentiment)
  select brand_id, id, 'Example Dental', true, 2, 'neutral' from probe_runs
  where brand_id = :'brand' and status = 'succeeded' order by id limit 3;
insert into citations (brand_id, run_id, position, url, title, domain, is_own)
  select brand_id, id, 1, 'https://list.example/best-clinics', 'Best clinics', 'list.example', false
  from probe_runs where brand_id = :'brand' and status = 'succeeded';
insert into scores (brand_id, engine, week, measured, ci_low, ci_high, runs, mentions, model_id, config_version)
  values (:'brand', 'chatgpt', date_trunc('week', now())::date, 19, 6, 41, 9, 3, 'test-model', 'test');
commit;
