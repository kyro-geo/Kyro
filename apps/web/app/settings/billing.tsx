import type { ReactNode } from "react";

import { Icon } from "@/components/icon";
import type { AccountRights, Billing, Brand, Catalog, Usage } from "@/lib/api";
import { date, dateTime } from "@/lib/words";

import {
  buyTopUp,
  cancelPlan,
  changePlan,
  openPortal,
  setExtraQuestions,
  startCheckout,
  undoScheduledChange,
} from "./actions";
import styles from "./settings.module.css";

type Currency = "USD" | "PKR";
type Period = "month" | "year";
type Plan = Catalog["plans"][number];

export const BILLING_NOTICES: Record<string, string> = {
  "billing-pending":
    "Sent to Stripe. Your plan changes as soon as Stripe confirms it, usually within a minute.",
  "billing-scheduled": "Scheduled. You keep your current plan until the next billing date.",
  "billing-undone": "The scheduled change is cancelled. Your plan stays as it is.",
  "billing-cancelled": "Your plan ends at the end of the paid period. Then you move to Free.",
  "billing-kept": "Your plan continues. Nothing was cancelled.",
  "billing-plan": "Add-ons start on a paid plan.",
  "billing-not-set-up": "Payments are not set up yet.",
  "billing-failed": "The payment service did not answer. Nothing was charged.",
  payment_declined: "Your payment did not go through. Your plan is unchanged.",
  payment_declined_schedule_cancelled:
    "Your payment did not go through. Your plan is unchanged, but the scheduled downgrade was cancelled: schedule it again if you still want it.",
  pkr_not_open: "PKR payments are not open yet. Choose USD for now.",
  checkout_done: "Stripe confirmed your payment. Your plan is updated.",
  stripe_open: "Stripe has not received this payment. Your plan is unchanged.",
  stripe_unconfirmed:
    "We could not confirm this payment with Stripe yet. Reload this page in a minute.",
  already_subscribed: "You already have a paid plan. Change it here, in the currency you pay in.",
  change_at_renewal: "Choose this when your paid period ends.",
  safepay_paid: "Safepay confirmed your payment. Your account is updated.",
  safepay_open: "Safepay has not received this payment. Nothing was charged.",
  safepay_failed: "The Safepay payment did not go through. Your plan is unchanged.",
  safepay_unconfirmed:
    "We could not confirm this payment with Safepay yet. Reload this page in a minute.",
  safepay_review:
    "This payment did not change your plan, because your account changed meanwhile. Contact us for a refund.",
  top_up_done: "Stripe confirmed your payment. The credits are added.",
};
export const BILLING_FAILURES = new Set([
  "billing-failed",
  "billing-not-set-up",
  "billing-plan",
  "payment_declined",
  "payment_declined_schedule_cancelled",
  "pkr_not_open",
  "already_subscribed",
  "change_at_renewal",
  "safepay_failed",
  "stripe_unconfirmed",
  "safepay_unconfirmed",
  "safepay_review",
]);

export function money(minor: number, currency: string): string {
  const units = minor / 100;
  const shown = units.toLocaleString("en-US", {
    minimumFractionDigits: Number.isInteger(units) ? 0 : 2,
    maximumFractionDigits: 2,
  });
  return currency === "PKR" ? `Rs ${shown}` : `$${shown}`;
}

function priceOf(item: { prices: Plan["prices"] }, currency: Currency, period: string) {
  return item.prices.find((p) => p.currency === currency && p.period === period);
}

function Card({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="card" aria-label={title}>
      <h2>{title}</h2>
      {children}
    </section>
  );
}

function Line({
  title,
  detail,
  children,
}: {
  title: string;
  detail: ReactNode;
  children?: ReactNode;
}) {
  return (
    <div className={styles.line}>
      <div>
        <strong>{title}</strong>
        <p className="muted">{detail}</p>
      </div>
      {children}
    </div>
  );
}

function Pill({ href, on, children }: { href: string; on: boolean; children: ReactNode }) {
  return (
    <a className="button pill" href={href} aria-current={on ? "true" : undefined}>
      {children}
    </a>
  );
}

const credits = (plan: Plan) => (plan.limits as Record<string, number | null>).credits_month ?? 0;

function limitText(plan: Plan): string {
  const limits = plan.limits as Record<string, number | null>;
  const brands = limits.brands ?? 1;
  return [
    `${brands} brand${brands === 1 ? "" : "s"}`,
    `${limits.questions ?? 0} questions`,
    `${plan.engines.length} engine${plan.engines.length === 1 ? "" : "s"}`,
    `${limits.credits_month ?? 0} credits`,
  ].join(" · ");
}

export function BillingTab({
  rights,
  billing,
  catalog,
  brands,
  currency,
  period,
  downgrade,
  cancelling,
}: {
  rights: AccountRights;
  billing: Billing;
  catalog: Catalog;
  brands: Brand[];
  currency: Currency;
  period: Period;
  downgrade: string | null;
  cancelling: boolean;
}) {
  const sub = billing.subscription;
  const paid = sub !== null && sub.provider !== null;
  const plans = catalog.plans;
  const current = plans.find((p) => p.id === rights.plan.id) ?? plans[0];
  if (!current) return <p className="note error">Plans could not be loaded.</p>;
  const scheduled = plans.find((p) => p.id === sub?.scheduled_plan_id);
  // PKR plans are prepaid periods (D-075): no renewal, card or downgrade to manage at a provider.
  const prepaid = paid && sub.provider === "safepay";
  // A paid plan is changed only in the currency it was bought in.
  const matches = !paid || prepaid === (currency === "PKR");
  const open = (currency === "USD" ? billing.usd_open : billing.pkr_open) && matches;
  const href = (changes: Record<string, string>) => {
    const query = new URLSearchParams({ tab: "billing", currency, period, ...changes });
    return `/settings?${query.toString()}`;
  };
  const target = plans.find((p) => p.id === downgrade && p.rank < current.rank && p.rank > 0);
  const targetBrands = target ? ((target.limits as Record<string, number | null>).brands ?? 1) : 0;
  const live = brands; // GET /brands lists live brands only.
  const topUp = catalog.add_ons.find((a) => a.id === "credits_10");
  const extra = catalog.add_ons.find((a) => a.id === "questions_25");
  const extraOn = billing.extra_questions[0];
  const topUpPrice = topUp ? priceOf(topUp, currency, "once") : undefined;
  const extraPrice = extra ? priceOf(extra, currency, "month") : undefined;
  const paidPrice = sub?.period ? priceOf(current, "USD", sub.period) : undefined;
  const status =
    rights.source === "trial" && rights.trial_ends_at
      ? `Trial until ${dateTime(rights.trial_ends_at)}. Then Free, unless you choose a plan. Your data is kept.`
      : rights.source === "grace"
        ? // 7 days: GRACE in apps/api/kyro_api/entitlements.py (BR-52).
          "Payment is overdue. Your plan stays for 7 days while Stripe retries the payment."
        : current.rank === 0
          ? "Free forever. Your data and history are kept."
          : sub?.cancel_at_period_end
            ? `Ends ${dateTime(sub.current_period_end)}, then Free. Your data is kept.`
            : prepaid
              ? `Paid until ${dateTime(sub.current_period_end)}. It does not renew by itself.`
              : sub
                ? `${paidPrice ? `${money(paidPrice.amount_minor, "USD")} per ` : "Billed each "}${sub.period === "year" ? "year" : "month"} · renews ${date(sub.current_period_end)}`
                : `Current period ends ${dateTime(rights.cycle_end)}.`;
  const next = plans.find((p) => p.rank === current.rank + 1);
  // The button of the current plan keeps the period that is paid now; the plans below follow the
  // switch above them, beside their price.
  const kept = ((paid && sub.period) || period) as Period;
  const nextPrice = next && priceOf(next, currency, kept);
  const upgrade = (plan: Plan, label: string, per: Period = period) =>
    !paid || prepaid ? (
      // An upgrade of a prepaid plan keeps the period it was paid for.
      <form action={startCheckout}>
        <input type="hidden" name="plan" value={plan.id} />
        <input type="hidden" name="period" value={prepaid ? (sub.period ?? per) : per} />
        <input type="hidden" name="currency" value={currency} />
        <button className="button primary" type="submit" disabled={!open}>
          {label}
        </button>
      </form>
    ) : (
      <form action={changePlan}>
        <input type="hidden" name="plan" value={plan.id} />
        <input type="hidden" name="period" value={per} />
        <button className="button primary" type="submit" disabled={!open}>
          {label}
        </button>
      </form>
    );
  return (
    <>
      {billing.test_mode && (
        <p className="note info" role="note">
          Test mode: no real payments. Test cards only, for example 4242 4242 4242 4242 on Stripe.
          PKR payments use Safepay&apos;s sandbox.
        </p>
      )}
      <div className={styles.toggles} role="group" aria-label="Currency and billing period">
        <span className="muted">Currency</span>
        <Pill href={href({ currency: "PKR" })} on={currency === "PKR"}>
          PKR · Safepay
        </Pill>
        <Pill href={href({ currency: "USD" })} on={currency === "USD"}>
          USD · Stripe
        </Pill>
        <span className="muted push">Billing</span>
        <Pill href={href({ period: "month" })} on={period === "month"}>
          Monthly
        </Pill>
        <Pill href={href({ period: "year" })} on={period === "year"}>
          Yearly · 2 months free
        </Pill>
      </div>
      {currency === "PKR" && !billing.pkr_open && (
        <p className="note" role="note">
          PKR payments are not open yet. Prices are shown; choose USD to pay now.
        </p>
      )}

      {!matches && (
        <p className="note" role="note">
          Your plan is paid in {prepaid ? "PKR" : "USD"}. Switch the currency above to change it.
        </p>
      )}

      <section className={`card ${styles.current}`} aria-label="Current plan">
        <div>
          <span className="tag">Current plan</span>
          <p className={styles.name}>{current.name}</p>
          <p className="muted">{status}</p>
        </div>
        <div className={styles.actions}>
          {next && nextPrice && (
            <div>
              {upgrade(next, `Upgrade to ${next.name}`, kept)}
              <small className="muted">
                {money(nextPrice.amount_minor, currency)} a {kept}
                {paid &&
                  (prepaid
                    ? ". You pay only the difference for the time left."
                    : ". Applies at once with a prorated charge.")}
              </small>
            </div>
          )}
          {prepaid && (
            <form action={startCheckout}>
              <input type="hidden" name="plan" value={sub.plan_id} />
              <input type="hidden" name="period" value={sub.period ?? "month"} />
              <input type="hidden" name="currency" value="PKR" />
              <button className="button" type="submit" disabled={!billing.pkr_open}>
                Pay the next {sub.period ?? "month"}
              </button>
            </form>
          )}
          {paid && !prepaid && !sub.cancel_at_period_end && !cancelling && (
            <a className="button" href={href({ cancel: "1" })}>
              Cancel plan
            </a>
          )}
          {paid && !prepaid && sub.cancel_at_period_end && (
            <form action={cancelPlan}>
              <input type="hidden" name="keep" value="yes" />
              <button className="button primary" type="submit">
                Keep my plan
              </button>
            </form>
          )}
        </div>
        {scheduled && sub && (
          <div className="note" role="status">
            Your plan moves to {scheduled.name} on {dateTime(sub.current_period_end)}. Until then
            you keep {current.name}.
            <form action={undoScheduledChange}>
              <button className="button" type="submit">
                Keep {current.name}
              </button>
            </form>
          </div>
        )}
        {paid && !prepaid && cancelling && !sub.cancel_at_period_end && (
          <div className="note" role="alert">
            Your plan stays active until {dateTime(sub.current_period_end)}, then moves to Free.
            Your data is kept, and history follows the Free limit of 30 days. No fee.
            <form action={cancelPlan}>
              <button className="button primary" type="submit">
                Confirm cancel
              </button>{" "}
              <a className="button" href={href({})}>
                Keep plan
              </a>
            </form>
          </div>
        )}
      </section>

      <div className={styles.plans}>
        {plans.map((plan) => {
          const isCurrent = plan.id === current.id;
          const price = priceOf(plan, currency, plan.rank === 0 ? "month" : period);
          const up = plan.rank > current.rank;
          return (
            <section
              key={plan.id}
              className={`card ${styles.plan}`}
              aria-label={plan.name}
              aria-current={isCurrent ? "true" : undefined}
            >
              <strong>
                {plan.name} {isCurrent && <span className="tag">Current</span>}
              </strong>
              <p className={styles.price}>
                {price ? money(price.amount_minor, currency) : "Not priced"}
                <span className="muted">
                  {plan.rank === 0 ? "" : period === "year" ? " /yr" : " /mo"}
                </span>
              </p>
              <p className="muted">{limitText(plan)}</p>
              {isCurrent ? (
                <button className="button" type="button" disabled>
                  Your plan
                </button>
              ) : plan.rank === 0 ? null : up ? (
                upgrade(plan, paid && !prepaid ? "Upgrade" : `Choose ${plan.name}`)
              ) : paid && !prepaid ? (
                <a className="button" href={`${href({ downgrade: plan.id })}#downgrade`}>
                  Downgrade
                </a>
              ) : null}
            </section>
          );
        })}
      </div>
      {target && sub && !prepaid && (
        <section className="card" id="downgrade" aria-label={`Downgrade to ${target.name}`}>
          <h2>Downgrade to {target.name}</h2>
          <ul className="muted">
            <li>
              Takes effect on your next billing date, {dateTime(sub.current_period_end)}. You keep{" "}
              {current.name} until then.
            </li>
            <li>
              Questions above {(target.limits as Record<string, number | null>).questions ?? 0} and
              competitors above{" "}
              {(target.limits as Record<string, number | null>).competitors_per_brand ?? 0} for each
              brand are paused, not deleted.
            </li>
            {live.length > targetBrands && (
              <li>
                One brand stays active; the other {live.length - targetBrands} are archived with
                their history.
              </li>
            )}
            {credits(target) < credits(current) && (
              <li>Your monthly credits become {credits(target)}.</li>
            )}
          </ul>
          <form action={changePlan}>
            <input type="hidden" name="plan" value={target.id} />
            <input type="hidden" name="period" value={sub.period ?? period} />
            {live.length > targetBrands && (
              <>
                <label htmlFor="keep_brand_id">Brand that stays active</label>
                <select id="keep_brand_id" name="keep_brand_id" defaultValue={live[0]?.id}>
                  {live.map((b) => (
                    <option key={b.id} value={b.id}>
                      {b.name ?? b.domain}
                    </option>
                  ))}
                </select>
              </>
            )}
            <div className={styles.toggles}>
              <button className="button primary" type="submit" name="when" value="period_end">
                Downgrade on {dateTime(sub.current_period_end)}
              </button>
              <button className="button" type="submit" name="when" value="now">
                Switch now, no refund
              </button>
              <a className="button" href={href({})}>
                Cancel
              </a>
            </div>
          </form>
        </section>
      )}

      <Card title="Add-ons">
        <Line
          title="10 extra credits"
          detail="Valid 12 months. Kyro spends monthly credits first, then top-ups."
        >
          <form action={buyTopUp}>
            <input type="hidden" name="currency" value={currency} />
            <button className="button" type="submit" disabled={!paid || !open}>
              Buy · {topUpPrice ? money(topUpPrice.amount_minor, currency) : "not priced"}
            </button>
          </form>
        </Line>
        <Line
          title="25 extra tracked questions"
          detail={
            extraOn
              ? `Added. Removing keeps them to ${dateTime(extraOn.current_period_end)}; questions above your limit are then paused, not deleted.`
              : "Added to your monthly limit until you remove them."
          }
        >
          <form action={setExtraQuestions}>
            <input type="hidden" name="quantity" value={extraOn ? "0" : "1"} />
            <button
              className="button"
              type="submit"
              disabled={!paid || prepaid || currency === "PKR" || !open}
            >
              {extraOn ? "Remove" : "Add"} ·{" "}
              {extraPrice ? `${money(extraPrice.amount_minor, currency)}/mo` : "not priced"}
            </button>
          </form>
        </Line>
        {!paid && <p className="muted">Add-ons start on a paid plan.</p>}
        {currency === "PKR" && (
          <p className="muted">Extra tracked questions are sold on USD plans only for now.</p>
        )}
      </Card>

      <Card title="Payment">
        <Line
          title="Payment method"
          detail={
            billing.has_customer
              ? "Manage your card in Stripe’s customer portal."
              : prepaid
                ? "Each PKR period is paid through Safepay: card, JazzCash, Easypaisa or Raast."
                : "No payment method yet. Stripe asks for one when you choose a plan."
          }
        >
          <form action={openPortal}>
            <button className="button" type="submit" disabled={!billing.has_customer}>
              Change card
            </button>
          </form>
        </Line>
        <Line
          title="Billing email"
          detail="Receipts go to the address set in Stripe’s customer portal."
        >
          <form action={openPortal}>
            <button
              className="button"
              type="submit"
              aria-label="Change billing email"
              disabled={!billing.has_customer}
            >
              Change
            </button>
          </form>
        </Line>
      </Card>

      {(paid || billing.invoices.length > 0) && (
        <Card title="Invoices">
          {billing.invoices.length === 0 ? (
            <p className="muted">No invoices yet.</p>
          ) : (
            <div className="scroll">
              <table>
                <caption className="muted">
                  Source: payments confirmed by Stripe or Safepay.
                </caption>
                <thead>
                  <tr>
                    <th scope="col">Date</th>
                    <th scope="col">Number</th>
                    <th scope="col">Amount</th>
                    <th scope="col">Status</th>
                    <th scope="col" aria-label="Download" />
                  </tr>
                </thead>
                <tbody>
                  {billing.invoices.map((invoice, index) => (
                    <tr key={`${invoice.number ?? ""}${invoice.issued_at}${index}`}>
                      <td>{dateTime(invoice.issued_at)}</td>
                      <td>
                        {invoice.number ?? (invoice.description === "top_up" ? "Top-up" : "—")}
                      </td>
                      <td>{money(invoice.amount_minor, invoice.currency)}</td>
                      <td>
                        <span
                          className={`tag${invoice.status === "paid" ? " success" : invoice.status === "failed" ? " error" : ""}`}
                        >
                          {invoice.status.charAt(0).toUpperCase() + invoice.status.slice(1)}
                        </span>
                      </td>
                      <td>
                        {invoice.pdf_url || invoice.hosted_url ? (
                          <a
                            className="button"
                            href={invoice.pdf_url || invoice.hosted_url || undefined}
                            rel="noreferrer"
                            target="_blank"
                          >
                            Download
                          </a>
                        ) : null}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <p className="muted">
            Upgrades apply at once with a prorated charge. If a USD payment fails, Stripe retries
            for 7 days and your plan stays until then.
          </p>
        </Card>
      )}
    </>
  );
}

function Meter({
  label,
  about,
  used,
  limit,
  note,
  plan,
}: {
  label: string;
  about?: string;
  used: number;
  limit: number | null;
  note?: string;
  plan: string;
}) {
  if (limit === 0) {
    return (
      <div className={`row ${styles.use}`}>
        <strong>{label}</strong>
        {about && <span className="muted">{about}</span>}
        <span className="tag push">
          <Icon name="lock" size={14} /> Not on {plan}
        </span>
      </div>
    );
  }
  const share = limit ? Math.min(100, Math.round((used / limit) * 100)) : 0;
  return (
    <div className={styles.use}>
      <div className="row">
        <strong>{label}</strong>
        {about && <span className="muted">{about}</span>}
        {limit !== null && <span className="muted push">{share}% used</span>}
      </div>
      {limit !== null && (
        <progress
          className={styles.meter}
          max={limit}
          value={Math.min(used, limit)}
          aria-label={`${label}: ${share}% used`}
        />
      )}
      <div className="muted">
        {used} of {limit ?? "unlimited"}
        {note && ` ${note}`}
      </div>
    </div>
  );
}

const ACTIONS: Record<string, string> = {
  rewrite_section: "Page rewrite",
  article: "Article",
  refresh: "Article refresh",
  article_refresh: "Article refresh",
  faq: "Question and answer block",
  json_ld: "Structured data (JSON-LD)",
  offsite_draft: "Off-Site draft, up to your plan's monthly limit",
  page_builder_page: "Page Builder page",
  suggest_metadata: "Suggested metadata",
};
const STATES: Record<string, string> = {
  reserved: "Held",
  released: "Refunded",
};

const daysTo = (at: string) => Math.max(0, Math.ceil((Date.parse(at) - Date.now()) / 86_400_000));

export function UsageTab({
  usage,
  catalog,
  billing,
  plan,
  pagesRead,
}: {
  usage: Usage;
  catalog: Catalog | null;
  billing: Billing | null;
  plan: string;
  /** The pages that the last crawl of the brand on screen could read. */
  pagesRead: number | null;
}) {
  const { credits } = usage;
  const costs = catalog?.credit_costs ?? {};
  const shared = usage.brands.used > 1;
  const days = daysTo(usage.cycle_end);
  const answers = usage.engine_answers.reduce((sum, row) => sum + row.answers, 0);
  const provider = billing?.subscription?.provider;
  const currency: Currency = provider === "safepay" ? "PKR" : "USD";
  const topUp = catalog?.add_ons.find((a) => a.id === "credits_10");
  const price = topUp && priceOf(topUp, currency, "once");
  const canBuy = Boolean(provider && (currency === "PKR" ? billing?.pkr_open : billing?.usd_open));
  return (
    <>
      <Card title="Plan usage">
        <p className="muted">
          {plan && `${plan} · `}
          {date(usage.cycle_start)} to {date(usage.cycle_end)} · resets in {days}{" "}
          {days === 1 ? "day" : "days"}
        </p>
        <Meter
          plan={plan}
          label="Credits"
          about="Rewrites, articles, Page Builder, metadata"
          used={credits.monthly - credits.monthly_left}
          limit={credits.monthly}
          note={`used · ${credits.monthly_left} left${credits.held ? ` · ${credits.held} held for drafts in progress` : ""}${shared ? " · shared across brands" : ""}`}
        />
        {credits.extra.map((grant) => (
          <Line
            key={`${grant.kind}${grant.expires_at}`}
            title="Top-up credits"
            detail={`${grant.left} of ${grant.credits} left · valid until ${dateTime(grant.expires_at)}`}
          />
        ))}
        <Meter
          plan={plan}
          label="Tracked questions"
          about={shared ? "Shared pool across brands" : "AI Queries"}
          used={usage.questions.used}
          limit={usage.questions.limit}
          note="active questions. Pausing a question frees its slot."
        />
        <Meter
          plan={plan}
          label="Competitors"
          about="In the whole account"
          used={usage.competitors.used}
          limit={usage.competitors.limit}
        />
        <Meter
          plan={plan}
          label="Spot-checks"
          about="Re-run up to 5 pinned questions now"
          used={usage.spot_checks.used}
          limit={usage.spot_checks.limit}
          note="this month"
        />
        <Meter
          plan={plan}
          label="Off-Site drafts"
          about="Replies, listings, reviews · no credits"
          used={usage.offsite_drafts.used}
          limit={usage.offsite_drafts.limit}
          note="this month"
        />
        <Meter plan={plan} label="Brands" used={usage.brands.used} limit={usage.brands.limit} />
        {pagesRead !== null ? (
          <Meter
            plan={plan}
            label="Pages per scan"
            about="Website crawl"
            used={pagesRead}
            limit={usage.pages_per_scan}
            note={`pages on your last scan · ${usage.scans_today.used} of ${usage.scans_today.limit ?? "unlimited"} scans today`}
          />
        ) : (
          usage.pages_per_scan !== null && (
            <Line title="Pages per scan" detail={`Up to ${usage.pages_per_scan} on each scan`} />
          )
        )}
        <div className="note info">
          <strong>Measurement</strong>
          <br />
          {answers} {answers === 1 ? "answer" : "answers"} since {date(usage.week)}, for all your
          brands: weekly runs, re-runs and spot-checks. Included, no credits.
        </div>
        <p className="muted">
          Kyro stops at a limit and never charges overages. Unused monthly credits do not roll over.
          Readiness checks use no AI calls and are not counted.
        </p>
      </Card>
      <Card title="AI answers by engine this week">
        {usage.engine_answers.length === 0 ? (
          <p className="muted">No answers yet this week.</p>
        ) : (
          <div className={`cols-4 ${styles.answers}`}>
            {usage.engine_answers.map((row) => (
              <section key={row.engine} className="card kpi" aria-label={row.name}>
                <span className="muted">{row.name}</span>
                <strong>{row.answers}</strong>
              </section>
            ))}
          </div>
        )}
      </Card>
      {Object.keys(costs).length > 0 && (
        <Card title="What uses credits">
          <table>
            <thead>
              <tr>
                <th scope="col">Action</th>
                <th scope="col">Credits</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(costs).map(([action, credits]) => (
                <tr key={action}>
                  <td>{ACTIONS[action] ?? action}</td>
                  <td>{credits}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="muted">
            Credits are held when writing starts, charged when the result is delivered, and returned
            if the writing fails or you reject every edit.
          </p>
        </Card>
      )}
      <Card title="Recent activity">
        {usage.recent.length === 0 ? (
          <p className="muted">No credits used yet.</p>
        ) : (
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  <th scope="col">When</th>
                  <th scope="col">What</th>
                  <th scope="col">Used</th>
                  <th scope="col">Cost</th>
                </tr>
              </thead>
              <tbody>
                {usage.recent.map((item, index) => (
                  <tr key={`${item.at}${index}`}>
                    <td>{dateTime(item.at)}</td>
                    <td>{ACTIONS[item.action] ?? item.action}</td>
                    <td>{item.quantity}</td>
                    <td>
                      {item.credits} {item.credits === 1 ? "credit" : "credits"}
                      {item.state !== "charged" &&
                        ` · ${(STATES[item.state] ?? item.state).toLowerCase()}`}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
      <section className="card" aria-label="Need more this month?">
        <Line
          title="Need more this month?"
          detail={`Buy 10 credits, or move up a plan for a larger allowance.${provider ? "" : " Add-ons start on a paid plan."}`}
        >
          {price && (
            <form action={buyTopUp}>
              <input type="hidden" name="currency" value={currency} />
              <button className="button" type="submit" disabled={!canBuy}>
                Buy 10 credits · {money(price.amount_minor, currency)}
              </button>
            </form>
          )}
          <a className="button primary" href="/settings?tab=billing">
            See plans
          </a>
        </Line>
      </section>
    </>
  );
}
