/**
 * Documentation (S-2, FR-9.5), after the prototype's text. Every price, limit, credit cost and
 * weight is read from the plans configuration and GET /api/method, never written here (D-082).
 * Features that are not built yet say so. Blocks: "p:" paragraph, "h:" heading, "l:" list item,
 * "n:" note.
 */
import type { Catalog, Method } from "@/lib/api";
import { ENGINE_NAMES } from "@/lib/competitors";
import { actionName, cardLines, money, priceOf, trialPlan } from "@/lib/pricing";

export type Context = { catalog: Catalog | null; method: Method | null };
export type Doc = { slug: string; group: string; title: string; body: (c: Context) => string[] };

export const NO_GUARANTEE =
  "Kyro cannot guarantee rankings, mentions in AI answers, traffic or customers.";
const LATER = "n:Not available yet. It is listed so the plans stay honest; it is not built.";
const UNLOADED = "n:The current numbers could not be loaded. Try again in a moment.";

const pct = (share: number) => `${Math.round(share * 100)}%`;
const names = (engines: string[]) => engines.map((e) => ENGINE_NAMES[e] ?? e).join(", ");

function plans({ catalog }: Context): string[] {
  if (!catalog) return [UNLOADED];
  const trial = trialPlan(catalog);
  return [
    "p:Prices are per month, and yearly billing costs less (shown on the pricing page). Pay in USD through Stripe, or in PKR through Safepay with a card, JazzCash, Easypaisa or Raast. Both run in test mode today: no real payment is taken.",
    ...catalog.plans.map((plan) => {
      const usd = priceOf(plan, "USD", "month");
      const pkr = priceOf(plan, "PKR", "month");
      const price =
        plan.rank === 0
          ? "free"
          : [usd && money(usd.amount_minor, "USD"), pkr && money(pkr.amount_minor, "PKR")]
              .filter(Boolean)
              .join(" or ") + " a month";
      return `l:${plan.name} (${price}): ${cardLines(plan).join("; ")}.`;
    }),
    "h:Trial, upgrades and cancelling",
    ...(trial
      ? [
          `l:A new account gets a ${trial.trial_days}-day ${trial.name} trial with no card, once per email address and website domain. When it ends, the account moves to Free unless you choose a plan, and your data is kept.`,
        ]
      : []),
    "l:Upgrades apply at once with a prorated charge.",
    "l:Downgrades apply on your next billing date. Questions above the new limit are paused, not deleted. Moving from Agency keeps one brand active and archives the rest with their history.",
    "l:Cancel any time. Access continues to the end of the paid period, then the account moves to Free.",
    "n:Kyro stops at a limit and never charges overages. Everything that does not use credits keeps working when credits run out.",
  ];
}

function credits({ catalog, method }: Context): string[] {
  if (!catalog) return [UNLOADED];
  const topUp = catalog.add_ons.find((a) => a.grants === "credits");
  const extra = catalog.add_ons.find((a) => a.grants === "questions");
  const both = (item: { prices: Catalog["add_ons"][number]["prices"] }, period: string) =>
    (["USD", "PKR"] as const)
      .map((c) => priceOf(item, c, period))
      .filter((p) => p !== undefined)
      .map((p) => money(p.amount_minor, p.currency))
      .join(" or ");
  const spot = catalog.plans
    .filter((p) => (p.limits as Record<string, number>).spot_checks_month)
    .map((p) => `${(p.limits as Record<string, number>).spot_checks_month} on ${p.name}`)
    .join(", ");
  return [
    "p:A credit pays for AI writing. Measuring never costs credits: probes, spot-checks, crawls and scans come out of your plan limits.",
    "h:What uses credits",
    ...Object.entries(catalog.credit_costs).map(
      ([action, n]) =>
        `l:${actionName(action)}: ${n === 0 ? "no credits" : `${n} credit${n === 1 ? "" : "s"}`}.`,
    ),
    "h:How credits are charged",
    "l:You see the cost before you generate.",
    "l:Credits are reserved when generation starts and charged only when the result is delivered. A retry never charges twice.",
    "l:Credits are returned if the AI provider fails, or if you reject every edit Kyro proposed for a page.",
    "l:The monthly allowance resets on your billing date and does not roll over.",
    ...(topUp || extra ? ["h:Add-ons"] : []),
    ...(topUp
      ? [
          `l:Top-ups: ${topUp.name} for ${both(topUp, "once")}${topUp.valid_months ? `, valid for ${topUp.valid_months} months` : ""}, used after the monthly credits.`,
        ]
      : []),
    ...(extra
      ? [`l:Extra questions: ${extra.name} for ${both(extra, "month")} a month on any paid plan.`]
      : []),
    "h:How measurement runs",
    "l:Each tracked question is asked once a week on every engine in your plan, about one-seventh of the questions each day.",
    method
      ? `l:An answer that flips, or a question whose mention rate is between ${pct(method.rerun_low)} and ${pct(method.rerun_high)}, gets one more run.`
      : "l:An answer that flips, or a question whose mention rate is uncertain, gets one more run.",
    ...(spot ? [`l:Spot-checks re-run up to 5 pinned questions at once: ${spot} a month.`] : []),
    "h:Fair use",
    "l:Website scans and competitor refreshes have a daily limit per brand, and a daily spend cap protects the service.",
  ];
}

function cvi({ method }: Context): string[] {
  const w = method?.cvi_weights;
  return [
    "p:The Combined Visibility Index (CVI) is one number from 0 to 100, built from three parts.",
    ...(w
      ? [
          `l:${pct(w.measured)} Measured: how often engines name you in live answers.`,
          `l:${pct(w.readiness)} Readiness: how easy your website is for machines to read and trust.`,
          `l:${pct(w.google)} Google presence: clicks and impressions from your own Search Console.`,
          "n:These weights are design defaults. They have not yet been fitted to real outcomes, and will be calibrated once enough data exists.",
        ]
      : ["l:Measured.", "l:Readiness.", "l:Google presence.", UNLOADED]),
    "h:Confidence bands",
    `p:AI answers vary, so every measured score has a ${method ? pct(method.confidence) : "95%"} Wilson confidence band. A change is flagged only when the new band does not overlap the old one. Otherwise you see “within noise” or “No visible change yet”.`,
    "p:When a part is missing (for example Search Console is not connected), its weight is spread over the others and the screen says so.",
    method
      ? `n:Forecasts appear only after ${method.forecast_after_weeks} weekly points.`
      : "n:Forecasts appear only after several weekly points.",
  ];
}

export const DOCS: Doc[] = [
  {
    slug: "overview",
    group: "Getting started",
    title: "Overview",
    body: () => [
      "p:Kyro measures how often AI assistants name your business, explains why they do or do not, and helps you fix it. It is built for the moment a buyer asks an assistant for a recommendation.",
      "h:What Kyro does",
      "l:Measure: reads your site, scores its readiness, asks the engines your buyers’ questions and reads the answers.",
      "l:Compare: shows which competitors are named instead of you, and for which questions.",
      "l:Improve: diagnoses weak pages and rewrites them with facts you can check.",
      "l:Track: measures again every week and marks a fix Verified only when the result is clearly different from pages you left unchanged.",
      "h:What Kyro does not do",
      `p:Kyro never publishes, posts or submits anything for you. It writes and checks the content, and you decide when it goes live. ${NO_GUARANTEE}`,
      "n:Visibility scores are measured. Google numbers come from your own accounts. Anything estimated is labelled as an estimate.",
    ],
  },
  {
    slug: "quick-start",
    group: "Getting started",
    title: "Quick start",
    body: ({ catalog }) => {
      const free = catalog?.plans.find((p) => p.rank === 0);
      return [
        "p:Setup takes a few minutes. Most of it is confirming what Kyro has already worked out. You can go back on every step.",
        "h:Five steps",
        "l:1. Create an account and confirm your email. Kyro measures nothing before that.",
        "l:2. Enter your website address. Kyro reads it and drafts a profile of what you do, where and for whom.",
        "l:3. Confirm the profile and the competitors Kyro found. Edit anything that is wrong.",
        "l:4. Review the recommended questions, grouped by topic, and keep the ones that sound like your buyers.",
        "l:5. Run your first measurement. Your score per engine and the CVI appear on the dashboard.",
        free
          ? `n:On the Free plan the measurement uses ${names(free.engines)}, once, and the fixes are locked. Readiness checks use no AI calls.`
          : "n:Readiness checks use no AI calls.",
      ];
    },
  },
  {
    slug: "setup-and-crawl",
    group: "Measure",
    title: "Setup and website crawl",
    body: () => [
      "p:The crawl reads your public pages the way an assistant would: robots.txt, sitemap, titles, headings, text and structured data.",
      "h:What it collects",
      "l:Page titles, meta descriptions and heading structure.",
      "l:Existing JSON-LD, and which pages are missing it.",
      "l:Your name, services, locations and contact details.",
      "h:If a site cannot be read",
      "p:Some sites block crawlers or build their content only with scripts. Kyro tells you which pages it could not read, so a low readiness score is never silently caused by a blocked crawl. Kyro respects robots.txt with its own user agent.",
    ],
  },
  {
    slug: "ai-queries",
    group: "Measure",
    title: "AI Queries",
    body: () => [
      "p:AI Queries are the questions Kyro asks each engine. Each one is written the way a buyer would ask, and grouped under a topic.",
      "h:Working with queries",
      "l:Kyro recommends questions from your profile. You can edit, remove or add your own.",
      "l:Questions that contain your own name are kept out of Share of Voice, because the answer would name you anyway.",
      "l:Keep a stable core set. Changing everything weekly makes trends hard to read.",
      "h:How they run",
      "p:Each question is sent through the engine’s official API with web search on. Every answer is stored, so you can read what was said, who was named and which sources were cited.",
      "n:Answers from the APIs can differ from what the consumer apps show. Kyro never claims they are the same.",
    ],
  },
  { slug: "cvi", group: "Measure", title: "Visibility score (CVI)", body: cvi },
  {
    slug: "did-a-change-work",
    group: "Measure",
    title: "Did a change work?",
    body: () => [
      "p:A higher score after an edit does not prove the edit worked. AI answers vary from run to run, assistants change their sources, and your competitors change too. So Kyro compares pages you changed with similar pages you left alone.",
      "h:How a verdict is decided",
      "l:Held-out pages: Kyro keeps a few similar pages unchanged and measures them the same way.",
      "l:Enough time: a verdict needs at least three weekly snapshots. Before that it says “Too early”.",
      "l:The difference between the two, with a 95% band. “Helped” appears only when the whole band is above zero.",
      "l:“Unclear” is a normal result. It means the change could be noise, not that the edit was bad.",
      "h:What Kyro does not claim",
      `p:A verdict is observed after you published, compared with pages you left unchanged; it is not proof of cause. Changes without a held-out comparison are shown as before and after only, labelled weaker evidence. ${NO_GUARANTEE}`,
    ],
  },
  {
    slug: "dashboard",
    group: "Measure",
    title: "Dashboard",
    body: () => [
      "p:The dashboard puts the whole picture on one screen.",
      "l:The CVI and Readiness, each with how it was obtained.",
      "l:The measured score per engine, with its band and the previous week.",
      "l:Google clicks and AI-referral visits, from your own accounts once connected.",
      "l:Fix first: the open fixes in order of evidence.",
      "l:Did the changes work: the latest verdicts from Results.",
      "p:Every section shows its source and the date of its data. Missing data is labelled, never filled in.",
    ],
  },
  {
    slug: "competitors",
    group: "Measure",
    title: "Competitors",
    body: () => [
      "p:Kyro finds the businesses that AI names for your questions, whether or not you consider them competitors.",
      "h:What you see",
      "l:Share of Voice: how often each one is named, with its band and 8-week trend.",
      "l:Where they win: the questions where they are named and you are not, with the stored answers.",
      "l:Topic gaps: subjects their sites cover and yours does not.",
      "n:Keyword and traffic estimates from search data are not available yet.",
    ],
  },
  {
    slug: "improve-pages",
    group: "Improve",
    title: "Improve Pages",
    body: () => [
      "p:Improve Pages explains what is weak on a page for the questions you are losing, and rewrites the passage beside the original.",
      "h:Fact guard",
      "p:Every rewrite is checked against facts from your site or given by you. Anything unsupported is replaced with a placeholder such as [ADD VERIFIED PRICE], so nothing invented can slip through.",
      "h:Getting the result out",
      "l:Copy the HTML into your editor, or download it.",
      "l:Open a GitHub pull request so your team can review and merge it. Kyro never merges it.",
      "n:Kyro never publishes the change itself. You choose when it goes live.",
    ],
  },
  {
    slug: "blog-writer",
    group: "Improve",
    title: "Blog Writer",
    body: () => [
      "p:Blog Writer will draft articles for the questions where competitors are named and you are not, using only facts you or your site provide.",
      LATER,
    ],
  },
  {
    slug: "page-builder",
    group: "Improve",
    title: "Page Builder",
    body: () => [
      "p:Page Builder makes a set of pages you do not have yet, such as a service page for each city you serve, from one template and your own facts. It is on Pro and Agency. Kyro never publishes the pages: you download them, check them and add them to your site yourself.",
      "h:How it works",
      'l:Patterns: when three or more of your tracked questions differ only in a place, a service or an audience, Kyro proposes a pattern, such as "dentist in {city}".',
      "l:Template: Kyro drafts the fixed text of every page. Only marked parts like {{ city }} change per page. Replace every [DESCRIBE …] with your own words.",
      "l:Data: one row per page, with real facts that differ from the other rows. Rows without unique facts, rows that only change a name and places you do not really serve are rejected before any credit is used.",
      "l:Checks: before you pay, each page is checked for free for similarity to the other pages, unique text and unique facts. Flagged pages can still be written, but publishing many thin pages can harm your whole site in search.",
      "l:Writing: the estimate shows the credits before you confirm. Credits are charged only for pages delivered; a page whose opening fails the fact check is not charged.",
      "l:Download: one ZIP with an HTML and a text file per page, the list of addresses, a sitemap snippet, a hub page and a README of what to fix. FAQ schema is added only for pages with a FAQ, and local business schema only where you gave an address.",
      "h:Verification",
      'p:After a crawl finds your new pages by their address pattern, confirm they are live. Kyro then compares how often the pattern\'s questions mention you before and after, with ranges. Verified is shown only when the ranges do not overlap after at least two weekly snapshots; otherwise you see "No visible change yet". It is an observation, not proof of cause.',
    ],
  },
  {
    slug: "off-site",
    group: "Improve",
    title: "Off-Site",
    body: () => [
      "p:Off-Site will show where you are missing from the places AI cites (directories, listings, review sites and discussions) and prepare drafts. You post or submit everything yourself; Kyro never posts replies, writes reviews or submits listings.",
      LATER,
    ],
  },
  {
    slug: "integrations",
    group: "Account",
    title: "Integrations",
    body: () => [
      "p:Connect your own accounts to add real traffic data. You can disconnect at any time.",
      "l:Google Search Console: Google clicks, impressions and searches. Read-only.",
      "l:Google Analytics: visits, channels, countries and AI referral sources. Read-only.",
      "l:GitHub: lets Kyro open pull requests on the repository you choose. It never merges them.",
      "n:Numbers from these connections are tagged “Your accounts”, so they are never mixed up with measured or estimated figures.",
    ],
  },
  {
    slug: "weekly-email",
    group: "Account",
    title: "Weekly email",
    body: ({ catalog }) => {
      const on = catalog?.plans.filter((p) => p.features.weekly_email) ?? [];
      return [
        "p:Every Monday after 08:00 in your time zone, Kyro emails a short summary of the week that ended, one per brand.",
        "l:The Measured Score per engine with its 95% band. It says “up” or “down” only when the bands do not overlap; otherwise “within noise”.",
        "l:Engines with no complete weekly run are marked “not updated”. The others are still reported.",
        "l:Your top three fixes, competitor share of voice, sources cited for the first time or no longer cited, and the results of your changes.",
        "l:When nothing moved beyond the noise, it says “No visible change yet”. A week with no measurement sends no email.",
        on.length
          ? `p:Included on ${on.map((p) => p.name).join(", ")}. Turn it off in Settings, Notifications, or with the one-click unsubscribe link in every email.`
          : "p:Turn it off in Settings, Notifications, or with the one-click unsubscribe link in every email.",
        "n:If an email to your address bounces or is marked as spam, Kyro stops sending it (billing emails excepted) until you change your email address.",
        "h:The monthly report",
        "p:On the 1st of each month, plans with the PDF report also get a short email with a link to the report of each measured brand. Sign in, open it and choose “Save as PDF”. It has its own switch in Settings, Notifications.",
      ];
    },
  },
  { slug: "plans-and-credits", group: "Account", title: "Plans and credits", body: plans },
  {
    slug: "credits-and-limits",
    group: "Account",
    title: "How credits and add-ons work",
    body: credits,
  },
  {
    slug: "best-results",
    group: "Guides",
    title: "Getting the best results",
    body: () => [
      "h:A simple routine",
      "l:Week 1: fix readiness first. It is free, fast and in your control.",
      "l:Week 2: pick the three questions with the biggest gap and rewrite the pages that should answer them.",
      "l:Every week: read the tracking, and leave a fix alone for at least three measurements before judging it.",
      "h:Principles",
      "l:Answer questions directly, in the first sentence.",
      "l:Use real, specific facts. Placeholders are better than guesses.",
      "l:Keep your question set stable so trends mean something.",
      "l:Expect variation. A change counts only when the confidence bands stop overlapping.",
    ],
  },
  {
    slug: "limits",
    group: "Guides",
    title: "Limits and troubleshooting",
    body: () => [
      "h:Common situations",
      "l:“No visible change yet”: nothing clear has moved. Wait for more measurements before changing direction.",
      "l:Low readiness on a good site: check that the crawl could read your pages and is not blocked by robots rules or scripts.",
      "l:Scores differ between engines: each engine uses different sources. Read the engine’s own answers for the reason.",
      "l:An engine shows “not updated”: its provider was down or limited that week. The other engines keep working.",
      "h:Ask a question",
      "p:The Help page in the app passes your question to the Kyro team and shows the answer there.",
      "h:Limits",
      `p:Kyro cannot see private conversations and does not control what assistants say. It measures what they say to the questions you choose. ${NO_GUARANTEE}`,
    ],
  },
  {
    slug: "faq",
    group: "Guides",
    title: "FAQ",
    body: ({ catalog }) => {
      const rupees = catalog?.plans
        .filter((p) => p.rank > 0)
        .map((p) => {
          const price = priceOf(p, "PKR", "month");
          return price ? `${p.name} ${money(price.amount_minor, "PKR")}` : null;
        })
        .filter(Boolean)
        .join(", ");
      return [
        "h:Can I pay in rupees?",
        `p:Yes. Pay in PKR through Safepay with a card, JazzCash, Easypaisa or Raast.${rupees ? ` ${rupees} a month.` : ""} PKR plans are paid one period at a time and Kyro reminds you before a period ends. Payments run in test mode today.`,
        "h:Can I pay in dollars?",
        "p:Yes, by card through Stripe, monthly or yearly.",
        "h:Can you promise more customers?",
        `p:No. ${NO_GUARANTEE} Kyro shows what changed after you made a fix and says “No visible change yet” when nothing has moved.`,
        "h:Does Kyro publish anything for me?",
        "p:No. Kyro drafts. You act.",
      ];
    },
  },
];

export const docBySlug = (slug: string) => DOCS.find((d) => d.slug === slug);
