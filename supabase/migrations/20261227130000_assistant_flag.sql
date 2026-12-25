-- D-120: the in-app assistant (FR-8.5, FR-8.6) is built but off. The team turns it on in the admin
-- console once a model key is set and its answers were read on real accounts. Without this row it is
-- off too, so the code is safe before the migration.
insert into public.feature_flags (key, enabled, description) values
  ('assistant', false,
   'The chat assistant on every screen. It answers only from the measured data and passes the rest '
   'to the team as a support ticket (D-010, D-120). Needs the Claude key.')
on conflict (key) do nothing;
