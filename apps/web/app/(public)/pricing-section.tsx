import Link from "next/link";
import type { ReactNode } from "react";

import type { Catalog } from "@/lib/api";
import {
  cardLines,
  COMPARE,
  type Currency,
  type Period,
  PROVIDER,
  priceLine,
  trialPlan,
  yearlySaving,
} from "@/lib/pricing";

import styles from "./landing.module.css";

/** Who each plan is for. The limits and prices come from the configuration. */
const FOR: Record<string, string> = {
  free: "See where you stand",
  starter: "One business, measured weekly",
  pro: "One brand, every engine and tool",
  agency: "Client brands in one account",
};
const FEATURED = "pro";

/**
 * Pricing (FR-9.4, FT-105, D-127): USD/PKR and Monthly/Yearly toggles, plan cards, the trial line
 * and the full comparison. Credit costs and add-ons are one link away, in the Documentation. The
 * toggles are links, so they work without JavaScript, and every number comes from the plans
 * configuration.
 */
export function PricingSection({
  catalog,
  currency,
  period,
  path,
}: {
  catalog: Catalog | null;
  currency: Currency;
  period: Period;
  path: string;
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
      <p className={styles.center}>
        Pay in {currency} with {PROVIDER[currency]}.
        {catalog.test_mode && " Test mode: no real payment is taken yet."}
      </p>

      <ul className={styles.plans} aria-label="Plans">
        {catalog.plans.map((plan) => {
          const [amount, every] = priceLine(plan, currency, period)?.split(" /") ?? [];
          return (
            <li
              key={plan.id}
              className={`${styles.plan} ${plan.id === FEATURED ? styles.featured : ""}`}
            >
              <div className="row">
                <h3>{plan.name}</h3>
                {plan.id === FEATURED && <span className={styles.badge}>Most complete</span>}
              </div>
              {FOR[plan.id] && <p className={styles.for}>{FOR[plan.id]}</p>}
              <p className={styles.price}>
                {amount ?? "Price not set"}
                {every && <span> /{every}</span>}
              </p>
              {period === "year" && plan.rank > 0 && yearlySaving(plan, currency) && (
                <p className={styles.for}>{yearlySaving(plan, currency)}</p>
              )}
              <ul>
                {cardLines(plan).map((line) => (
                  <li key={line}>{line}</li>
                ))}
              </ul>
              <Link href="/signup">{plan.rank === 0 ? "Start free" : `Choose ${plan.name}`}</Link>
            </li>
          );
        })}
      </ul>
      {trial && (
        <p className={styles.center}>
          Every account starts with a {trial.trial_days}-day {trial.name} trial with no card. After
          that you choose a plan, or stay on {catalog.plans[0]?.name ?? "Free"} and keep your data.
        </p>
      )}
      <p className={styles.center}>
        <Link href="/docs/credits-and-limits">How credits and add-ons work</Link>
      </p>

      <details className={styles.compare}>
        <summary>Compare all plan features</summary>
        <div className="scroll">
          <table>
            <caption className="muted">All limits come from the plans configuration</caption>
            <thead>
              <tr>
                <th scope="col">Feature</th>
                {catalog.plans.map((p) => (
                  <th scope="col" key={p.id}>
                    {p.name}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {COMPARE.map((row) => (
                <tr key={row.label}>
                  <th scope="row">{row.label}</th>
                  {catalog.plans.map((p) => (
                    <td key={p.id}>{row.cell(p)}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </>
  );
}

function Toggle({ href, on, children }: { href: string; on: boolean; children: ReactNode }) {
  return (
    <a href={href} aria-current={on ? "true" : undefined}>
      {children}
    </a>
  );
}
