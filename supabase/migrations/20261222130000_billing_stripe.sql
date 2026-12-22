-- Phase 8: what the Stripe event handlers need (D-074).

-- Stripe does not deliver events in order. The `created` time of the newest event applied to this
-- row: an older event never moves a subscription back.
alter table public.subscriptions add column provider_event_at bigint;
-- The brand that stays live when a downgrade archives the others (Algorithm 15, step 5).
alter table public.subscriptions add column keep_brand_id uuid references public.brands (id)
  on delete set null;

-- A top-up is a one-off payment: its record is the payment, refunded or disputed later.
comment on column public.invoices.provider_invoice_id is
  'Stripe: the invoice (in_) of a subscription, or the payment intent (pi_) of a top-up.';
