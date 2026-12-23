-- Made-up Off-Site data for the browser test. Never used anywhere else. The sources are cited in
-- the stored answers of results.sql; no page is ever fetched.
\set ON_ERROR_STOP on
begin;
select b.id as brand from brands b join auth.users u on u.id = b.user_id where u.email = :'email' \gset
insert into citations (brand_id, run_id, position, url, title, domain, is_own)
  select r.brand_id, r.id, 2, 'https://www.reddit.com/r/lahore/comments/abc123/best_dentist_in_lahore/',
         'Best dentist in Lahore?', 'reddit.com', false
  from probe_runs r where r.brand_id = :'brand' and r.status = 'succeeded';
insert into citations (brand_id, run_id, position, url, title, domain, is_own)
  select r.brand_id, r.id, 3, 'https://lahore-business-directory.example/clinics', 'Lahore clinics',
         'lahore-business-directory.example', false
  from probe_runs r where r.brand_id = :'brand' and r.status = 'succeeded'
    and not exists (select 1 from mentions m where m.run_id = r.id and m.is_own);
insert into citations (brand_id, run_id, position, url, title, domain, is_own)
  select r.brand_id, r.id, 4, 'https://g.page/r/smile-studio', 'Smile Studio reviews', 'g.page', false
  from probe_runs r where r.brand_id = :'brand' and r.status = 'succeeded'
    and not exists (select 1 from mentions m where m.run_id = r.id and m.is_own);
commit;
