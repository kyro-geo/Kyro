-- Made-up tracked questions that form a Page Builder pattern, for the browser test only.
\set ON_ERROR_STOP on
begin;
select b.id as brand from brands b join auth.users u on u.id = b.user_id where u.email = :'email' \gset
insert into prompts (brand_id, text, normalized_text, is_branded, source, status)
  select :'brand', 'dentist in ' || city, 'dentist in ' || lower(city), false, 'user', 'suggested'
  from unnest(array['Gujranwala', 'Sialkot', 'Bahawalpur']) as city
  on conflict do nothing;
commit;
