-- "Test new query" (FR-2.12, BR-22, D-118): a question added during a week joins the weekly
-- measurement, and with it the score, at the next full week.

alter table public.prompts add column weekly_from date;
comment on column public.prompts.weekly_from is
  'The Monday of the first week in which it is asked weekly. Null: from the start.';
