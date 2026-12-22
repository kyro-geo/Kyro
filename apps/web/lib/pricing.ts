/**
 * The public pricing section (FR-9.4, FT-105). Every price, limit and credit cost comes from the
 * plans configuration (GET /api/plans); this file only turns it into words.
 */
import type { Catalog } from "@/lib/api";
import { ENGINE_NAMES } from "@/lib/competitors";

export type Plan = Catalog["plans"][number];
export type Currency = "USD" | "PKR";
export type Period = "month" | "year";

type Limits = Record<string, number | null | undefined>;
type Features = Record<string, boolean | string | null | undefined>;

/** The toggles' values from the address; PKR and Monthly by default, as the prototype. */
export const currencyOf = (value: unknown): Currency => (value === "USD" ? "USD" : "PKR");
export const periodOf = (value: unknown): Period => (value === "year" ? "year" : "month");

export const PROVIDER: Record<Currency, string> = {
  USD: "Stripe (card)",
  PKR: "Safepay (card, JazzCash, Easypaisa, Raast)",
};

export function money(minor: number, currency: string): string {
  const units = minor / 100;
  const shown = units.toLocaleString("en-US", {
    minimumFractionDigits: Number.isInteger(units) ? 0 : 2,
    maximumFractionDigits: 2,
  });
  return currency === "PKR" ? `Rs ${shown}` : `$${shown}`;
}

export function priceOf(item: { prices: Plan["prices"] }, currency: string, period: string) {
  return item.prices.find((p) => p.currency === currency && p.period === period);
}

/** "2 months free" when the yearly price is a whole number of monthly prices short of 12. */
export function yearlySaving(plan: Plan, currency: Currency): string | null {
  const month = priceOf(plan, currency, "month")?.amount_minor;
  const year = priceOf(plan, currency, "year")?.amount_minor;
  if (!month || !year) return null;
  const free = 12 - year / month;
  if (!Number.isInteger(free) || free <= 0) return null;
  return `${free} month${free === 1 ? "" : "s"} free`;
}

/** The price line of a card: "$19 /month", "$190 /year", "$0" for Free, null when not priced. */
export function priceLine(plan: Plan, currency: Currency, period: Period): string | null {
  if (plan.rank === 0) return money(0, currency);
  const price = priceOf(plan, currency, period);
  if (!price) return null;
  return `${money(price.amount_minor, currency)} /${period}`;
}

const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;

export function engineList(plan: Plan): string {
  return plan.engines.map((e) => ENGINE_NAMES[e] ?? e).join(", ");
}

export function history(limits: Limits): string {
  if (limits.history_days) return `${limits.history_days} days of history`;
  if (limits.history_months) return `${limits.history_months} months of history`;
  return "Full history";
}

/** The main limits of a card, in the prototype's order. */
export function cardLines(plan: Plan): string[] {
  const limits = plan.limits as Limits;
  const features = plan.features as Features;
  const brands = limits.brands ?? 1;
  const shared = brands > 1 ? ", shared" : "";
  const lines = [
    brands > 1 ? `Up to ${plural(brands, "brand")}` : "1 brand",
    `${plural(limits.questions ?? 0, "question")}${features.weekly_probing ? " tracked weekly" : ", measured once"}${shared}`,
    `Engines: ${engineList(plan)}`,
    `${plural(limits.competitors_per_brand ?? 0, "competitor")}${brands > 1 ? " per brand" : ""}`,
    `${plural(limits.pages_per_scan ?? 0, "page")} per scan`,
    `${plural(limits.credits_month ?? 0, "credit")} a month${shared}`,
    history(limits),
  ];
  if (!features.improve_fixes) lines.push("Fixes are locked (diagnosis is shown)");
  return lines;
}

const yes = (value: unknown) => (value === true ? "Yes" : value ? String(value) : "No");
const count = (value: number | null | undefined) =>
  value === null || value === undefined ? "Unlimited" : String(value);

/** "Compare all plan features": one row per limit or feature, a cell per plan. */
export const COMPARE: { label: string; cell: (plan: Plan) => string }[] = [
  { label: "Brands", cell: (p) => count((p.limits as Limits).brands) },
  {
    label: "Competitors per brand",
    cell: (p) => count((p.limits as Limits).competitors_per_brand),
  },
  { label: "Questions", cell: (p) => count((p.limits as Limits).questions) },
  {
    label: "Weekly tracking",
    cell: (p) => yes((p.features as Features).weekly_probing),
  },
  { label: "Engines", cell: engineList },
  { label: "Spot-checks a month", cell: (p) => count((p.limits as Limits).spot_checks_month) },
  { label: "Pages per scan", cell: (p) => count((p.limits as Limits).pages_per_scan) },
  { label: "Credits a month", cell: (p) => count((p.limits as Limits).credits_month) },
  {
    label: "Off-Site drafts a month",
    cell: (p) => count((p.limits as Limits).offsite_drafts_month),
  },
  { label: "Improve Pages fixes", cell: (p) => yes((p.features as Features).improve_fixes) },
  {
    label: "Google Analytics and Search Console",
    cell: (p) => yes((p.features as Features).google_data),
  },
  { label: "Share of Voice", cell: (p) => yes((p.features as Features).share_of_voice) },
  { label: "Export and GitHub pull requests", cell: (p) => yes((p.features as Features).export) },
  { label: "Weekly email", cell: (p) => yes((p.features as Features).weekly_email) },
  { label: "History kept", cell: (p) => history(p.limits as Limits) },
];

export const CREDIT_ACTIONS: Record<string, string> = {
  rewrite_section: "Rewrite a section",
  article: "Blog article",
  article_refresh: "Refresh an old article",
  faq: "FAQ answers",
  json_ld: "Structured data (JSON-LD)",
  page_builder_page: "Page Builder, per page",
  suggest_metadata: "Suggest metadata",
  offsite_draft: "Off-Site draft",
};

/** Unknown actions keep a readable name, so a new row in the configuration is still shown. */
export const actionName = (action: string) =>
  CREDIT_ACTIONS[action] ?? action.replaceAll("_", " ").replace(/^./, (c) => c.toUpperCase());

export function trialDays(catalog: Catalog): number {
  return Math.max(0, ...catalog.plans.map((p) => p.trial_days));
}

export function trialPlan(catalog: Catalog): Plan | undefined {
  return catalog.plans.find((p) => p.trial_days > 0);
}
