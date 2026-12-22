-- FR-5.4: "Open GitHub pull request" for a blog article is a Pro feature (SRS v1.7, Module 5).
-- Copy and download stay on every paid plan through `export`. This adds the gate the SRS names;
-- it changes no price, limit or credit cost.
update public.plans
set features = features || jsonb_build_object('article_pull_request', id in ('pro', 'agency'));
