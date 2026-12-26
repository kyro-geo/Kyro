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

type Cell = (limits: Limits, features: Features, plan: Plan) => string;

const YES = "Yes";
const NO = "No";
const yes = (value: unknown) => (value ? YES : NO);
const limit = (value: number | null | undefined) =>
  value === null || value === undefined ? "Unlimited" : value === 0 ? NO : String(value);
const many = (limits: Limits) => (limits.brands ?? 1) > 1;

/**
 * The comparison of the plans: a row per limit or feature, a cell per plan, in four groups. `main`
 * rows are always shown; the others open with "Compare all plan features". A cell that starts with
 * "Yes" is drawn as a tick and "No" as a dash.
 */
export const COMPARE: { title: string; rows: { label: string; main?: true; cell: Cell }[] }[] = [
  {
    title: "What you can track",
    rows: [
      {
        label: "Brands",
        main: true,
        cell: (l) => (many(l) ? `Up to ${l.brands}` : limit(l.brands)),
      },
      {
        label: "Competitors tracked",
        main: true,
        cell: (l) => limit(l.competitors_per_brand) + (many(l) ? " per brand" : ""),
      },
      {
        label: "Tracked questions",
        main: true,
        cell: (l, f) =>
          `${limit(l.questions)}, ${f.weekly_probing ? "weekly" : "measured once"}${many(l) ? ", shared" : ""}`,
      },
      { label: "AI engines", main: true, cell: (_l, _f, plan) => engineList(plan) },
      { label: "Question review in setup", cell: (_l, f) => yes(f.question_review) },
      { label: "Spot-checks a month", cell: (l) => limit(l.spot_checks_month) },
      {
        label: "Pages crawled per scan",
        main: true,
        cell: (l) => limit(l.pages_per_scan) + (many(l) ? " per brand" : ""),
      },
      {
        label: "Credits a month",
        main: true,
        cell: (l) => limit(l.credits_month) + (many(l) ? ", shared" : ""),
      },
    ],
  },
  {
    title: "What you can see",
    rows: [
      { label: "Dashboard, CVI and readiness", cell: () => YES },
      { label: "Google Analytics and Search Console", cell: (_l, f) => yes(f.google_data) },
      {
        label: "AI Queries and Accuracy Check",
        cell: (_l, f) => (f.ai_queries === "snapshot" ? "Snapshot" : yes(f.ai_queries)),
      },
      { label: "Share of Voice", cell: (_l, f) => yes(f.share_of_voice) },
      { label: "Topic gaps", cell: (_l, f) => yes(f.topic_gaps) },
      {
        label: "Competitor keyword tables",
        cell: (l) =>
          l.keyword_rows === null ? "Full" : l.keyword_rows ? `Top ${l.keyword_rows} rows` : NO,
      },
      { label: "New competitor pages alert", cell: (_l, f) => yes(f.new_competitor_pages) },
    ],
  },
  {
    title: "What you can improve",
    rows: [
      {
        label: "Improve Pages diagnosis and Fix first",
        cell: (_l, f) => (f.improve_diagnosis === "view" ? "View only" : yes(f.improve_diagnosis)),
      },
      {
        label: "Improve Pages fixes",
        cell: (_l, f) => (f.improve_fixes ? `${YES}, uses credits` : NO),
      },
      { label: "Blog Writer", cell: (_l, f) => (f.blog_writer ? `${YES}, uses credits` : NO) },
      { label: "Page Builder", cell: (_l, f) => (f.page_builder ? `${YES}, uses credits` : NO) },
      { label: "Off-Site drafts a month", cell: (l) => limit(l.offsite_drafts_month) },
      { label: "Copy, download and GitHub pull requests", cell: (_l, f) => yes(f.export) },
    ],
  },
  {
    title: "What you keep",
    rows: [
      { label: "Weekly email", cell: (_l, f) => yes(f.weekly_email) },
      {
        label: "PDF report",
        cell: (_l, f) =>
          f.pdf_report && f.white_label ? `${YES}, white-label` : yes(f.pdf_report),
      },
      { label: "History kept", main: true, cell: (l) => history(l) },
    ],
  },
];

export const compareCell = (row: { cell: Cell }, plan: Plan) =>
  row.cell(plan.limits as Limits, plan.features as Features, plan);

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
