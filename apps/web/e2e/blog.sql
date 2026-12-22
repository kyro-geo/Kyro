-- Made-up Blog Writer data for the browser test. Never used anywhere else.
\set ON_ERROR_STOP on
begin;
select b.id as brand from brands b join auth.users u on u.id = b.user_id where u.email = :'email' \gset
insert into tasks (brand_id, module, source, title, priority, status, why, dedupe_key)
  values (:'brand', 'blog_writer', 'topic', 'Dentist fees in Lahore', 'high',
          'in_progress', '["Smile Studio is named for 3 of your questions; you are not."]',
          'e2e:blog-fees')
  returning id as task \gset
insert into article_drafts (brand_id, task_id, mode, language, topic, format, title, body, version,
                            export_kind, exported_at)
  values (:'brand', :'task', 'own', 'en', 'Dentist fees in Lahore', 'guide', 'Dentist fees in Lahore',
          E'Check-ups at our Gulberg clinic cost [ADD VERIFIED STAT].\n\n## What affects the fee\n\n- The treatment you need\n- How many visits it takes',
          1, 'copy', now())
  returning id as draft \gset
insert into article_versions (brand_id, draft_id, version, label, title, body)
  values (:'brand', :'draft', 1, 'started', 'Dentist fees in Lahore', '');
commit;
