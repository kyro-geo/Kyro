-- Made-up Improve Pages data for the browser test. Never used anywhere else.
\set ON_ERROR_STOP on
begin;
select b.id as brand from brands b join auth.users u on u.id = b.user_id where u.email = :'email' \gset
insert into pages (brand_id, url, title, text) values
  (:'brand', 'https://shop.example/fees', 'Fees', '<p>Check-ups cost from Rs 2,000 at our Gulberg clinic.</p>')
  returning id as page \gset
insert into passages (brand_id, page_id, stable_id, text, content_hash) values
  (:'brand', :'page', 'p1', 'Our fees are fair.', encode(sha256('Our fees are fair.'), 'hex'))
  returning id as passage \gset
insert into tasks (brand_id, module, source, kind, title, target_url, page_id, passage_id, priority,
                   status, why, dedupe_key)
  values (:'brand', 'improve_pages', 'prompt', 'rewrite', 'Fees page', 'https://shop.example/fees',
          :'page', :'passage', 'high', 'in_progress',
          '["Smile Studio was named for \"dentist fees in Lahore\" instead of you."]', 'e2e:fees')
  returning id as task \gset
insert into opt_jobs (brand_id, task_id, page_id, type, status, finished_at)
  values (:'brand', :'task', :'page', 'rewrite_section', 'succeeded', now()) returning id as job \gset
insert into change_sets (brand_id, page_id, prompt_panel, export_kind, exported_at, detected_live_at)
  values (:'brand', :'page', '["dentist fees in Lahore"]', 'copy', now() - interval '1 day', now())
  returning id as change \gset
insert into edits (brand_id, job_id, passage_id, change_set_id, original, proposed, verdict, reason,
                   decision, final_text, decided_at, source_hash, position)
  values (:'brand', :'job', :'passage', :'change', 'Our fees are fair.',
          'Check-ups cost from Rs 2,000 at our Gulberg clinic.', 'accepted', null, 'accepted',
          'Check-ups cost from Rs 2,000 at our Gulberg clinic.', now(),
          encode(sha256('Our fees are fair.'), 'hex'), 1),
         (:'brand', :'job', :'passage', null, 'Call us to know more.',
          'Call us: 98% of patients are seen the same day.', 'flagged',
          'A number is not in your evidence.', null, null, null,
          encode(sha256('Our fees are fair.'), 'hex'), 2);
commit;
