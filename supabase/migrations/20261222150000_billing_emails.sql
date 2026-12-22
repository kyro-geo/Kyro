-- Billing emails (FR-10.18, BR-52, D-079). email_log already holds neither the address nor the text
-- of an email; each queued row now names what it is about (an invoice or a subscription period), so
-- the sender rebuilds the email from the stored records at send time, and retries with a backoff.
alter table public.email_log
  add column ref text,
  add column attempts integer not null default 0 check (attempts >= 0),
  add column next_attempt_at timestamptz not null default now();

alter table public.email_log
  add constraint email_log_billing_ref check (
    kind not in ('receipt', 'payment_failed', 'renewal_reminder') or ref is not null
  );

comment on column public.email_log.ref is
  'The provider invoice id (receipt, payment_failed) or "<subscription id>:<period end date>" '
  '(renewal_reminder). Never an address or text.';

create index email_log_due on public.email_log (next_attempt_at) where status = 'queued';
