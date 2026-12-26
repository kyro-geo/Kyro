import type { ReactNode } from "react";

import type { Catalog } from "@/lib/api";
import {
  COMPARE,
  compareCell,
  type Currency,
  type Period,
  PROVIDER,
  priceLine,
  trialPlan,
  yearlySaving,
} from "@/lib/pricing";
import { planQuery } from "@/lib/plan-choice";

import styles from "./landing.module.css";
import { Mark, PlanTable } from "./plan-table";

/** Who each plan is for. The limits and prices come from the configuration. */
const FOR: Record<string, string> = {
  free: "See where you stand",
  starter: "One business, measured weekly",
  pro: "One brand, every engine and tool",
  agency: "Client brands in one account",
};
const FEATURED = "pro";

/**
 * Pricing (FR-9.4, FT-105, D-127, D-130): USD/PKR and Monthly/Yearly toggles, one table of the plans
 * and their features (cards on a small screen), and the trial line. Credit costs and add-ons are in the Documentation. The
 * toggles are links, so they work without JavaScript, and every number comes from the plans
 * configuration.
 */
export function PricingSection({
  catalog,
  currency,
  period,
  path,
  notes = false,
}: {
  catalog: Catalog | null;
  currency: Currency;
  period: Period;
  path: string;
  /** The test-mode and trial lines. The landing page leaves them to the pricing page. */
  notes?: boolean;
}) {
  if (!catalog)
    return (
      <p className="note error" role="alert">
        Prices could not be loaded right now. Try again in a moment.
      </p>
    );
  const href = (changes: Partial<{ currency: Currency; period: Period }>) => {
    const query = new URLSearchParams({ currency, period, ...changes });
    return `${path}?${query.toString()}#pricing`;
  };
  const trial = trialPlan(catalog);
  const paid = catalog.plans.filter((p) => p.rank > 0);
  const saving = paid.map((p) => yearlySaving(p, currency)).find(Boolean);
  const plans = catalog.plans.map((plan) => {
    const [amount, every] = priceLine(plan, currency, period)?.split(" /") ?? [];
    const free = period === "year" && plan.rank > 0 ? yearlySaving(plan, currency) : null;
    return {
      plan,
      featured: plan.id === FEATURED,
      head: (
        <>
          <h3>{plan.name}</h3>
          {FOR[plan.id] && <p className={styles.for}>{FOR[plan.id]}</p>}
          <p className={styles.price}>
            {amount ?? "Price not set"}
            {every && <span> /{every}</span>}
          </p>
          {free && <p className={styles.for}>{free}</p>}
        </>
      ),
      action: (
        // Not a Link: it would open the payment page's address before the click.
        <a
          href={`/start?${planQuery({ plan: plan.id, period, currency })}`}
          className={styles.choose}
        >
          {plan.rank === 0 ? "Start free" : `Choose ${plan.name}`}
        </a>
      ),
    };
  });
  return (
    <>
      <div className={styles.toggles} role="group" aria-label="Currency and billing period">
        <div className={styles.toggle}>
          <Toggle href={href({ currency: "USD" })} on={currency === "USD"}>
            USD
          </Toggle>
          <Toggle href={href({ currency: "PKR" })} on={currency === "PKR"}>
            PKR
          </Toggle>
        </div>
        <div className={styles.toggle}>
          <Toggle href={href({ period: "month" })} on={period === "month"}>
            Monthly
          </Toggle>
          <Toggle href={href({ period: "year" })} on={period === "year"}>
            Yearly{saving ? ` · ${saving}` : ""}
          </Toggle>
        </div>
      </div>
      <p className={styles.aside}>
        Pay in {currency} with {PROVIDER[currency]}.
        {notes && catalog.test_mode && " Test mode: no real payment is taken yet."}
      </p>

      <PlanTable plans={plans} />

      {/* The same plans as cards: a table of five columns does not fit a small screen. */}
      <ul className={styles.cards} aria-label="Plans">
        {plans.map(({ plan, featured, head, action }) => (
          <li key={plan.id} className={featured ? styles.featured : undefined}>
            {head}
            <dl>{rowsOf(plan, true)}</dl>
            <details>
              <summary>All {plan.name} features</summary>
              <dl>{rowsOf(plan, false)}</dl>
            </details>
            {action}
          </li>
        ))}
      </ul>
      {notes && trial && (
        <p className={styles.aside}>
          Every account starts with a {trial.trial_days}-day {trial.name} trial with no card. After
          that you choose a plan, or stay on {catalog.plans[0]?.name ?? "Free"} and keep your data.
        </p>
      )}
    </>
  );
}

/** One plan's cells: the rows that always show, or the others. */
const rowsOf = (plan: Catalog["plans"][number], main: boolean) =>
  COMPARE.flatMap((group) => group.rows)
    .filter((row) => Boolean(row.main) === main)
    .map((row) => (
      <div key={row.label}>
        <dt>{row.label}</dt>
        <dd>
          <Mark value={compareCell(row, plan)} />
        </dd>
      </div>
    ));

function Toggle({ href, on, children }: { href: string; on: boolean; children: ReactNode }) {
  return (
    <a href={href} aria-current={on ? "true" : undefined}>
      {children}
    </a>
  );
}
