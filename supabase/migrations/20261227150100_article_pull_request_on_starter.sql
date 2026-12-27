-- D-139: the plan table and the pricing page give Starter GitHub pull requests, so a blog article
-- has them too, as page fixes already do. No price, limit or credit cost changes.
update public.plans
set features = features || jsonb_build_object('article_pull_request', true)
where id = 'starter';
