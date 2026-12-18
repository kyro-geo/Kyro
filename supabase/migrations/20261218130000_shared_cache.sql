-- D-046: the shared answer cache is built but off. The team turns it on in the admin console
-- once the first weekly cycle has run; only engines whose terms allow sharing (engines.may_cache,
-- Claude today) ever use it.
insert into public.feature_flags (key, enabled, description) values
  ('shared_cache', false,
   'Serve one paid answer to every brand asking the same generic question in the same market, '
   'language and UTC week, on engines whose terms allow it (D-008, D-046).')
on conflict (key) do nothing;

-- D-046: the cache keys on the run's own week (Monday in its user's time zone), so a retry or a
-- run planned just after local midnight never takes another week's answer.
comment on column public.shared_answers.week is
  'Monday of the ISO week of the runs it answers, in their users'' time zone (D-046).';
