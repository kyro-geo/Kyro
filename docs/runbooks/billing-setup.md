# Billing setup (Stripe test mode, Safepay sandbox)

Kyro never creates, changes or deletes anything in the Stripe or Safepay dashboards. The team does these steps by hand, in **test mode** or the **sandbox** only, and records in `docs/QUESTIONS.md` (Q-016, Q-017) the names of the values it stored. Never paste a key in chat, an issue or a pull request.

Live mode stays off. The API refuses to start with a `sk_live_` or `rk_live_` key unless `BILLING_LIVE_MODE=true`, and that needs a legal entity first (Q-004).

**Status, 23 December 2026:** Stripe steps 1 and 3 are done for the team's test account, and local events are forwarded with the Stripe CLI (step 2). Step 4 is a dashboard setting and is not confirmed. **27 December 2026:** the test endpoint points to the API of the live site and has every event of step 2; an event has still to arrive. A Pro plan was bought with a test card. Safepay's keys are set and its sandbox checkout opens (D-109).

## Stripe (USD)

### 1. Products and prices
In the Stripe dashboard, with **Test mode** on, open Product catalogue > Add product. Create the products below with these exact amounts. They are the amounts of the `prices` table (`supabase/migrations/20261217110000_plans.sql`); if they ever differ, the table wins and the Stripe price must be replaced.

| Key in `STRIPE_PRICE_IDS` | Product | Price | Billing |
|---|---|---|---|
| `starter:month` | Kyro Starter | $19.00 | Recurring, monthly |
| `starter:year` | Kyro Starter | $190.00 | Recurring, yearly |
| `pro:month` | Kyro Pro | $49.00 | Recurring, monthly |
| `pro:year` | Kyro Pro | $490.00 | Recurring, yearly |
| `agency:month` | Kyro Agency | $99.00 | Recurring, monthly |
| `agency:year` | Kyro Agency | $990.00 | Recurring, yearly |
| `credits_10:once` | Kyro 10 credits | $5.00 | One-off |
| `questions_25:month` | Kyro 25 extra questions | $15.00 | Recurring, monthly |

Store the eight price IDs as one JSON object on one line, for example:

```
STRIPE_PRICE_IDS={"starter:month":"price_...","starter:year":"price_...","pro:month":"price_...","pro:year":"price_...","agency:month":"price_...","agency:year":"price_...","credits_10:once":"price_...","questions_25:month":"price_..."}
```

Check each amount against the table by eye. A script for this is still in `BACKLOG.md` (`check_stripe_prices.py`).

### 2. Webhook endpoint
Developers > Webhooks > Add endpoint:
- URL: `<API_URL>/api/webhooks/stripe`
- API version: `2026-12-16.endive` (the version in `STRIPE_API_VERSION`)
- Events: `checkout.session.completed`, `checkout.session.async_payment_succeeded`, `customer.subscription.created`, `customer.subscription.updated`, `customer.subscription.deleted`, `invoice.paid`, `invoice.payment_failed`, `charge.refunded`, `charge.dispute.created`

`<API_URL>` is the public address of the API, never the address of the web app: with the Vercel address every event fails (this happened until 27 December 2026). Two old events that Kyro ignores may stay on.

Reveal the signing secret (`whsec_...`) and store it as `STRIPE_WEBHOOK_SECRET`.

On a development computer, the Stripe CLI forwards test events instead: `stripe listen --latest --forward-to localhost:8000/api/webhooks/stripe` (`--latest` gives the API version above). It prints its own `whsec_` secret for that session.

### 3. Customer Portal
Settings > Billing > Customer portal: allow updating payment methods and viewing invoices. Switch off plan changes and cancellation in the portal, because Kyro makes those itself (they must go through the entitlement rules).

### 4. Failed payments
Settings > Billing > Subscriptions and emails > Manage failed payments: Smart Retries with the last retry within **7 days**, then **cancel the subscription**. This matches the 7-day grace period of BR-52. Leave Stripe's own customer emails off; Kyro sends the billing emails.

### 5. Tax
Leave Stripe Tax off until the team has a legal entity and tax registrations (Q-004). Kyro's `STRIPE_TAX_ENABLED` stays `false` until then.

### 6. Check
With the stack running and the variables set, buy Starter monthly in Settings > Plan & billing with the test card `4242 4242 4242 4242`. Choose USD: PKR prices go to Safepay. The plan changes when you return, because Kyro reads the payment from Stripe (D-134). Then check that the webhook also arrived: the API log shows `webhook_processed`, and Stripe shows answer 200. The next steps need the webhook. Then upgrade to Pro, schedule a downgrade, undo it, cancel, buy 10 credits, and use `4000 0000 0000 0341` (attaches but fails) to see the grace notice.

## Safepay (PKR), sandbox only

PKR checkout is open when `SAFEPAY_ENABLED=true`; live mode is refused (D-075, D-109).

1. In the Safepay sandbox dashboard, copy the API key (`SAFEPAY_API_KEY`) and the secret key (`SAFEPAY_SECRET_KEY`).
2. Developers > Endpoints: add `<API_URL>/api/webhooks/safepay` and copy its shared secret as `SAFEPAY_WEBHOOK_SECRET`.
3. Set `SAFEPAY_ENABLED=true`, pay one Starter month with a sandbox card, and check that Safepay returns you to Settings > Plan & billing with "Safepay confirmed your payment". This works on a development computer, without a webhook. Once the API has a public address, also check:
   - the API log shows `webhook_processed` for `payment.succeeded`, not `webhook_signature_invalid`;
   - the plan changed once, although both the return and the webhook confirm it;
   - the stored event has the `evt_` token and the tracker.
4. Record the result in Q-017. If the signature fails, keep the flag off and record the raw header and the body length (never the body) for the fix.
- Partial refunds (`charge.refunded` with `refunded` false) leave the top-up credits in place and are logged as `stripe_partial_refund`: decide by hand whether to adjust credits in the admin console.

### Safepay orders that need the team

- `safepay_order_stale` in the log: a PKR payment arrived after the account changed (an upgrade priced for a period that has ended or been renewed, or a PKR payment while a USD plan is active). It bought nothing. Refund it in the Safepay dashboard.
- `safepay_amount_differs`: the paid amount is not the order's amount. Nothing is applied; check the payment in the Safepay dashboard and refund or contact the customer.
- `safepay_partial_refund`: nothing changes in Kyro. Decide by hand whether to adjust credits or the plan in the admin console.

### Account deletion that Stripe blocks (D-078)
Delete account first cancels every Stripe subscription of the account, then asks Stripe again. If any request fails, nothing is deleted and the customer sees "We could not stop your paid plan". Common causes:
- **A revoked or restricted key (401, 403).** Fix the key; the customer can then try again.
- **A subscription id Stripe no longer knows (404).** This happens, for example, after test data was cleared in the dashboard. Check in the Stripe dashboard that the customer has no running subscription. Then mark the row ended: `update subscriptions set status = 'ended' where provider_subscription_id = '<id>'`. After that, delete the Stripe customer, or remove its `billing_customers` row. The customer can then delete the account.
