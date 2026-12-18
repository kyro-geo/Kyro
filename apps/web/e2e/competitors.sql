-- Made-up competitor data for the browser test. Never used anywhere else.
\set ON_ERROR_STOP on
begin;
select b.id as brand from brands b join auth.users u on u.id = b.user_id where u.email = :'email' \gset
insert into competitors (brand_id, name, domain, source) values (:'brand', 'Smile Studio', 'smile.example', 'user')
  returning id as rival \gset
insert into pages (brand_id, competitor_id, url, title) values
  (:'brand', :'rival', 'https://smile.example/teeth-whitening', 'Teeth Whitening Prices')
  returning id as page \gset
-- Two ended weeks on ChatGPT. You: 4 then 6 of 10 answers; Smile Studio: 7 then 7.
insert into sov_snapshots (brand_id, competitor_id, engine, week, k, n, questions, engines,
                           answered_through, config_version)
select :'brand', who, e, (date_trunc('week', now()) - make_interval(weeks => w))::date,
       case when who is null then (case w when 2 then 4 else 6 end) else 7 end, 10, 10,
       array['chatgpt'], now() - make_interval(weeks => w), 'test'
from (values (null::uuid), (:'rival'::uuid)) as b(who), (values (null::text), ('chatgpt')) as g(e),
     (values (1), (2)) as x(w);
insert into topic_gaps (brand_id, topic, dedupe_key, competitor_ids, page_ids, coverage)
  values (:'brand', 'Teeth Whitening Prices', 'topic:teeth whitening prices', array[:'rival'::uuid],
          array[:'page'::uuid], 'none');
insert into topic_gap_counts (brand_id, status, own_pages, competitor_pages, config_version)
  values (:'brand', 'counted', 8, 6, 'test');
commit;
