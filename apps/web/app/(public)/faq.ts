import type { Catalog } from "@/lib/api";
import { ENGINE_NAMES } from "@/lib/competitors";
import { money, priceOf, trialPlan } from "@/lib/pricing";

/** The prototype's FAQ; prices and limits are read from the configuration. */
export function faqs(catalog: Catalog | null): { q: string; a: string }[] {
  const free = catalog?.plans.find((p) => p.rank === 0);
  const limits = (free?.limits ?? {}) as Record<string, number | null>;
  const freeEngines = free?.engines.map((e) => ENGINE_NAMES[e] ?? e).join(" and ");
  const trial = catalog && trialPlan(catalog);
  const rupees = catalog?.plans
    .filter((p) => p.rank > 0)
    .map((p) => {
      const price = priceOf(p, "PKR", "month");
      return price ? `${p.name} ${money(price.amount_minor, "PKR")}` : null;
    })
    .filter(Boolean)
    .join(", ");
  return [
    {
      q: "What is GEO, and how is it different from SEO?",
      a: "GEO means making your business easy for AI assistants to find, understand and recommend. SEO targets a list of links on Google; GEO targets the single answer an assistant gives. They overlap, and Kyro shows both.",
    },
    {
      q: "How is the score calculated?",
      a: "The Combined Visibility Index combines how often AI names you, how ready your website is, and your Google presence. The weights, the formula and its limits are in the Documentation.",
    },
    {
      q: "Why can my results change from week to week?",
      a: "AI answers vary. Kyro shows confidence bands and flags a change only when the new range does not overlap the old one.",
    },
    {
      q: "Does Kyro publish anything for me?",
      a: "No. Kyro writes and checks the content. You copy it, download it or open a pull request, and you decide when it goes live. Kyro never posts replies or submits listings for you.",
    },
    {
      q: "What does the free plan include?",
      a: free
        ? `A scan of up to ${limits.pages_per_scan ?? 0} pages, ${limits.questions ?? 0} recommended questions measured once on ${freeEngines}, and your visibility score. Fixes unlock on a paid plan.${trial ? ` Every new account gets a ${trial.trial_days}-day ${trial.name} trial with no card.` : ""}`
        : "See the pricing section.",
    },
    {
      q: "Can I pay in rupees?",
      a: `Yes. Pay in PKR through Safepay with a card, JazzCash, Easypaisa or Raast, or in USD through Stripe.${rupees ? ` ${rupees} a month.` : ""}`,
    },
    {
      q: "Can you promise more customers?",
      a: "No, and no honest tool can. Kyro shows what changed after you made a fix and says “No visible change yet” when nothing has moved.",
    },
  ];
}
