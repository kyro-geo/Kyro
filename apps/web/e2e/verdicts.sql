-- Made-up held-out verdict for the browser test (fixture 1 of docs/results_hand_calculation.md).
-- Never used anywhere else.
\set ON_ERROR_STOP on
begin;
select b.id as brand from brands b join auth.users u on u.id = b.user_id where u.email = :'email' \gset
select id as change from change_sets where brand_id = :'brand' order by created_at desc limit 1 \gset
insert into verdicts (brand_id, change_set_id, week, snapshots, tests, evidence, verdict, reason,
                      changed_questions, changed_before_k, changed_before_n, changed_after_k,
                      changed_after_n, held_questions, held_before_k, held_before_n, held_after_k,
                      held_after_n, net, ci_low, ci_high, level, engines, model_changed, method)
  values (:'brand', :'change', date_trunc('week', now())::date - 7, 3, 1, 'held_out', 'helped',
          null, 3, 1, 12, 8, 9, 4, 3, 16, 2, 12, 0.82639, 0.44214, 1.21064, 0.95,
          '{chatgpt}', false, 'w01-2026-12-1');
commit;
