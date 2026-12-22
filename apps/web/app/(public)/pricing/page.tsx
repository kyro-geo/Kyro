import type { Metadata } from "next";

import { publicCatalog } from "@/lib/api";
import { currencyOf, periodOf } from "@/lib/pricing";

import styles from "../landing.module.css";
import { PricingSection } from "../pricing-section";

export const metadata: Metadata = {
  title: "Pricing · Kyro",
  description: "Kyro plans in PKR and USD, monthly or yearly, with credits and add-ons.",
};

/** The pricing page (FR-9.4): the same section as the landing page. */
export default async function PricingPage({ searchParams }: PageProps<"/pricing">) {
  const params = await searchParams;
  const catalog = await publicCatalog();
  return (
    <section id="pricing" className={styles.section} aria-labelledby="pricing-title">
      <p className={styles.eyebrow}>Pricing</p>
      <h1 id="pricing-title" className={styles.title}>
        Plans you can read in one minute
      </h1>
      <p className={styles.lead}>Month to month, or yearly. Cancel any time.</p>
      <PricingSection
        catalog={catalog}
        currency={currencyOf(params.currency)}
        period={periodOf(params.period)}
        path="/pricing"
      />
    </section>
  );
}
