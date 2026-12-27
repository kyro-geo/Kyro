-- D-138: no free trial. A new account is on Free, and Starter starts with its payment. A trial that
-- is already running keeps its own end date in `subscriptions`.
update public.plans set trial_days = 0 where trial_days <> 0;
