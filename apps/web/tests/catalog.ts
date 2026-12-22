import type { Catalog } from "@/lib/api";

/** The plans configuration as the migrations seed it (supabase/migrations/20261217110000_plans.sql). */
const limits = (questions: number, extra: Record<string, number | null>) => ({
  brands: 1,
  competitors_per_brand: 0,
  questions,
  spot_checks_month: 0,
  pages_per_scan: 10,
  credits_month: 0,
  offsite_drafts_month: 0,
  history_days: null,
  history_months: null,
  ...extra,
});
const features = (on: boolean) => ({
  weekly_probing: on,
  improve_fixes: on,
  google_data: on,
  share_of_voice: on,
  export: on,
  weekly_email: on,
});
const prices = (usd: number, pkr: number) => [
  { currency: "PKR", period: "month", amount_minor: pkr },
  { currency: "PKR", period: "year", amount_minor: pkr * 10 },
  { currency: "USD", period: "month", amount_minor: usd },
  { currency: "USD", period: "year", amount_minor: usd * 10 },
];

export const CATALOG: Catalog = {
  test_mode: true,
  plans: [
    {
      id: "free",
      name: "Free",
      rank: 0,
      on_sale: false,
      trial_days: 0,
      engines: ["gemini"],
      limits: limits(10, { history_days: 30 }),
      features: features(false),
      prices: [
        { currency: "PKR", period: "month", amount_minor: 0 },
        { currency: "USD", period: "month", amount_minor: 0 },
      ],
    },
    {
      id: "starter",
      name: "Starter",
      rank: 1,
      on_sale: false,
      trial_days: 14,
      engines: ["chatgpt", "gemini", "perplexity"],
      limits: limits(15, {
        competitors_per_brand: 2,
        pages_per_scan: 50,
        credits_month: 20,
        history_months: 6,
      }),
      features: features(true),
      prices: prices(1900, 399900),
    },
    {
      id: "pro",
      name: "Pro",
      rank: 2,
      on_sale: false,
      trial_days: 0,
      engines: ["chatgpt", "gemini", "perplexity", "claude"],
      limits: limits(40, { competitors_per_brand: 5, pages_per_scan: 100, credits_month: 60 }),
      features: features(true),
      prices: prices(4900, 999900),
    },
    {
      id: "agency",
      name: "Agency",
      rank: 3,
      on_sale: false,
      trial_days: 0,
      engines: ["chatgpt", "gemini", "perplexity", "claude"],
      limits: limits(75, {
        brands: 5,
        competitors_per_brand: 5,
        pages_per_scan: 100,
        credits_month: 200,
      }),
      features: features(true),
      prices: prices(9900, 2099900),
    },
  ],
  add_ons: [
    {
      id: "credits_10",
      name: "10 credits",
      grants: "credits",
      quantity: 10,
      valid_months: 12,
      prices: [
        { currency: "USD", period: "once", amount_minor: 500 },
        { currency: "PKR", period: "once", amount_minor: 140000 },
      ],
    },
    {
      id: "questions_25",
      name: "25 extra questions",
      grants: "questions",
      quantity: 25,
      valid_months: null,
      prices: [
        { currency: "USD", period: "month", amount_minor: 1500 },
        { currency: "PKR", period: "month", amount_minor: 299900 },
      ],
    },
  ],
  credit_costs: { article: 3, offsite_draft: 0, rewrite_section: 2, suggest_metadata: 1 },
};
