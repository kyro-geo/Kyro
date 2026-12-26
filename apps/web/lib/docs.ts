/**
 * Documentation (S-2, FR-9.5), after the prototype's text. Every price, limit, credit cost and
 * weight is read from the plans configuration and GET /api/method, never written here (D-082).
 * Features that are not available yet say so. Blocks: "p:" paragraph, "h:" heading, "l:" list item,
 * "s:" numbered step, "n:" note.
 */
import type { Catalog, Method } from "@/lib/api";
import { ENGINE_NAMES } from "@/lib/competitors";
import { actionName, cardLines, money, priceOf, trialPlan } from "@/lib/pricing";

export type Context = { catalog: Catalog | null; method: Method | null };
export type Doc = {
  slug: string;
  group: string;
  title: string;
  about: string;
  body: (c: Context) => string[];
};

export const NO_GUARANTEE =
  "Kyro cannot guarantee rankings, mentions in AI answers, traffic or customers.";
const UNLOADED = "n:The current numbers could not be loaded. Try again in a moment.";

const pct = (share: number) => `${Math.round(share * 100)}%`;
const names = (engines: string[]) => engines.map((e) => ENGINE_NAMES[e] ?? e).join(", ");

/** "Starter, Pro and Agency": the plans whose configuration has the feature. */
const onPlans = (catalog: Catalog, feature: string) =>
  listed(
    catalog.plans
      .filter((p) => (p.features as Record<string, unknown>)[feature])
      .map((p) => p.name),
  );

/** "30 on Starter, 150 on Pro and 500 on Agency". Plans without any are left out. */
const perPlan = (catalog: Catalog, limit: string) =>
  listed(
    catalog.plans
      .filter((p) => (p.limits as Record<string, number | null>)[limit])
      .map((p) => `${(p.limits as Record<string, number | null>)[limit]} on ${p.name}`),
  );

const listed = (items: string[]) =>
  items.length > 1
    ? `${items.slice(0, -1).join(", ")} and ${items.at(-1)}`
    : (items[0] ?? "no plan");

function plans({ catalog }: Context): string[] {
  if (!catalog) return [UNLOADED];
  const trial = trialPlan(catalog);
  return [
    "p:Pay in USD through Stripe, or in PKR through Safepay with a card, JazzCash, Easypaisa or Raast. Yearly billing costs less; the pricing page shows both.",
    ...(catalog.test_mode ? ["n:Payments are in test mode. No real money is taken yet."] : []),
    "h:The plans",
    ...catalog.plans.map((plan) => {
      const usd = priceOf(plan, "USD", "month");
      const pkr = priceOf(plan, "PKR", "month");
      const price =
        plan.rank === 0
          ? ""
          : [usd && money(usd.amount_minor, "USD"), pkr && money(pkr.amount_minor, "PKR")]
              .filter(Boolean)
              .join(" or ") + " a month";
      return `l:${plan.name}${price && ` (${price})`}: ${cardLines(plan).join("; ")}.`;
    }),
    "h:Trial, upgrades and cancelling",
    ...(trial
      ? [
          `l:A new account gets a ${trial.trial_days}-day ${trial.name} trial with no card, once per email address and website domain. When it ends, the account moves to Free unless you choose a plan, and your data is kept.`,
        ]
      : []),
    "l:Upgrade: applies at once. You pay the price difference for the time that is left.",
    "l:Downgrade: applies on your next billing date. Questions above the new limit are paused, not deleted. From Agency, one brand stays active and the others are archived with their history.",
    "l:Cancel: any time, without a fee. You keep the plan to the end of the paid period, then move to Free.",
    "n:Kyro stops at a limit and never charges more than your plan.",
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
  const spots = perPlan(catalog, "spot_checks_month");
  return [
    "p:Credits pay only for AI writing. Measuring, scans, spot-checks and Off-Site drafts never use them; they have their own limits in your plan.",
    "h:What uses credits",
    ...Object.entries(catalog.credit_costs).map(
      ([action, n]) =>
        `l:${actionName(action)}: ${n === 0 ? "no credits" : `${n} credit${n === 1 ? "" : "s"}`}.`,
    ),
    "h:How credits are charged",
    "l:You see the cost before you generate.",
    "l:You are charged only when the text is delivered. A retry never charges twice.",
    "l:Credits come back if the AI provider fails, or if you reject every edit for a page.",
    "l:Monthly credits reset on your billing date and do not roll over.",
    ...(topUp || extra ? ["h:Add-ons"] : []),
    ...(topUp
      ? [
          `l:Top-ups: ${topUp.name} for ${both(topUp, "once")}${topUp.valid_months ? `, valid for ${topUp.valid_months} months` : ""}, used after the monthly credits.`,
        ]
      : []),
    ...(extra
      ? [`l:Extra questions: ${extra.name} for ${both(extra, "month")} a month on any paid plan.`]
      : []),
    "h:How often Kyro measures",
    "l:On a paid plan, each question is asked once a week on every engine in your plan, spread over the days.",
    method
      ? `l:An answer that flips, or a question whose mention rate is between ${pct(method.rerun_low)} and ${pct(method.rerun_high)}, gets one more run.`
      : "l:An answer that flips, or a question whose mention rate is uncertain, gets one more run.",
    ...(spots === "no plan"
      ? []
      : [`l:Spot-checks ask up to 5 pinned questions again: ${spots} a month.`]),
    "h:Fair use",
    "p:Website scans and competitor refreshes have a daily limit for each brand, and a daily spend cap protects the service.",
  ];
}

function cvi({ method }: Context): string[] {
  const w = method?.cvi_weights;
  return [
    "p:The Combined Visibility Index (CVI) is one number from 0 to 100. It has three parts.",
    "h:What it is made of",
    ...(w
      ? [
          `l:${pct(w.measured)} Measured: how often engines name you in live answers.`,
          `l:${pct(w.readiness)} Readiness: how easy your website is for machines to read and trust.`,
          `l:${pct(w.google)} Google presence: clicks and impressions from your own Search Console.`,
          "n:These weights are design defaults. They have not yet been fitted to real outcomes, and will be calibrated once enough data exists.",
        ]
      : ["l:Measured.", "l:Readiness.", "l:Google presence.", UNLOADED]),
    "h:When a change is real",
    `p:AI answers vary, so every measured score has a ${method ? pct(method.confidence) : "95%"} Wilson confidence band. Kyro calls a change real only when the new band does not overlap the old one. Otherwise it says “within noise” or “No visible change yet”.`,
    "h:When a part is missing",
    "p:If Search Console is not connected, for example, its weight is spread over the other parts and the screen says so.",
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
    about: "What Kyro does, and what it never does.",
    body: () => [
      "p:People now ask AI assistants which business to choose. Kyro measures how often those assistants name yours, shows why, and helps you improve the pages they read.",
      "h:How it works",
      "s:Measure: Kyro reads your website and asks the assistants the questions your customers ask.",
      "s:Understand: you see who is named, which sources are cited and what your pages are missing.",
      "s:Act: Kyro orders the fixes and drafts them from your own facts. You review and publish.",
      "s:Verify: Kyro measures again and compares the pages you changed with similar pages you left alone.",
      "h:What Kyro never does",
      "l:Publish, post or send anything for you.",
      "l:Invent a number, a quotation or a review.",
      "l:Promise a result.",
      "h:Where the numbers come from",
      "p:Scores come from stored AI answers. Google figures come from your own accounts. Anything estimated is labelled as an estimate, and missing data is labelled as missing.",
    ],
  },
  {
    slug: "quick-start",
    group: "Getting started",
    title: "Quick start",
    about: "From your web address to your first score.",
    body: ({ catalog }) => {
      const free = catalog?.plans.find((p) => p.rank === 0);
      return [
        "p:You need your website address and an email address. You can go back on every step, and setup continues where you left it.",
        "h:Set up your business",
        "s:Create an account and confirm your email. Nothing is measured before that.",
        "s:Enter your website address. Kyro reads the site and drafts a profile: what you do, where and for whom.",
        "s:Correct anything that is wrong in the profile.",
        "s:Choose your questions. Keep the ones that sound like your customers, and add your own.",
        "s:Let Kyro ask them. You see the progress while the answers arrive.",
        "s:Choose the competitors to follow, if your plan includes them.",
        "s:Connect Google and GitHub now, or later in Settings.",
        "h:What to look at first",
        "l:The dashboard: your score for each assistant, and the questions that name you.",
        "l:Fix first: the open fixes, with the strongest evidence at the top.",
        ...(free
          ? [
              `n:The Free plan asks ${names(free.engines)} once and shows the diagnosis. Weekly measuring and writing need a paid plan.`,
            ]
          : []),
      ];
    },
  },
  {
    slug: "key-terms",
    group: "Getting started",
    title: "Key terms",
    about: "The words on the screens, in one line each.",
    body: ({ method }) => [
      "l:Engine: an AI assistant that Kyro asks, such as ChatGPT or Gemini.",
      "l:Mention: an answer that names your business.",
      "l:Citation: a web page that an answer gives as its source.",
      "l:Measured Score: how often one engine names you, from 0 to 100.",
      "l:Readiness: how easily machines can read, understand and trust your website.",
      "l:CVI: the Combined Visibility Index, one number from the measured score, readiness and Google presence.",
      `l:Confidence band: the range the true value is probably in${method ? `, at ${pct(method.confidence)} confidence` : ""}. Few answers give a wide band.`,
      "l:Within noise: the change is too small to tell apart from chance.",
      "l:Share of Voice: how often each business is named in the same set of answers.",
      "l:Citation gap: a page that AI cites for a competitor and not for you.",
      "l:Verified: the result improved clearly after you published. It is an observation, not proof of cause.",
    ],
  },
  {
    slug: "setup-and-crawl",
    group: "Measure",
    title: "Website Scan",
    about: "What Kyro reads on your site, and what to do when it cannot.",
    body: ({ catalog }) => [
      "p:The scan reads your public pages the way an assistant would, then scores how ready they are. It uses no credits.",
      "h:What it checks",
      "l:Access: robots rules, blocked pages, and text that appears only after scripts run.",
      "l:Content: titles, headings and direct answers to your questions.",
      "l:Brand clarity: your name, services, locations and contact details.",
      "l:Structured data: which pages have JSON-LD, and which need it.",
      "h:How many pages",
      ...(catalog ? [`p:${perPlan(catalog, "pages_per_scan")} pages for each scan.`] : [UNLOADED]),
      "h:If a page cannot be read",
      "l:Check that robots.txt does not block it. Kyro always respects robots.txt.",
      "l:Check that a firewall does not stop unknown visitors.",
      "l:Make sure that the main text is in the page itself, not added by a script.",
      "p:Kyro lists the pages it could not read, so a blocked page never looks like a bad page.",
    ],
  },
  {
    slug: "ai-queries",
    group: "Measure",
    title: "AI Queries",
    about: "The questions, the stored answers and the Accuracy Check.",
    body: ({ catalog }) => [
      "p:AI Queries are the questions Kyro asks each engine for you, grouped by topic. Kyro uses the official APIs with web search on, and stores every answer.",
      "h:Read an answer",
      "p:Open a question to see what each engine said, who it named, in which order, and the sources it cited.",
      "h:Choose good questions",
      "l:Write them the way a customer speaks, with the service and the place.",
      "l:Keep most of them the same from week to week. A new set of questions starts a new trend.",
      "l:A question with your own name in it does not count in Share of Voice, because the answer would name you anyway.",
      "h:Accuracy Check",
      "p:Kyro compares what the assistants say about you with the facts on your site. Each claim is Supported, Contradicted or Unverifiable. Start with the contradicted ones: they often come from an old or unclear page.",
      ...(catalog
        ? [
            "h:Spot-checks",
            `p:A spot-check asks up to 5 pinned questions again now, without waiting for the week. Spot-checks a month: ${perPlan(catalog, "spot_checks_month")}.`,
          ]
        : []),
      "n:Answers from the APIs can differ from what the consumer apps show. Kyro never claims that they are the same.",
    ],
  },
  {
    slug: "cvi",
    group: "Measure",
    title: "Visibility score (CVI)",
    about: "How the score is built, and when a change is real.",
    body: cvi,
  },
  {
    slug: "dashboard",
    group: "Measure",
    title: "Dashboard",
    about: "What each part of the first screen tells you.",
    body: () => [
      "p:The dashboard answers three questions: how visible you are, what moved, and what to do next.",
      "l:Combined Visibility Index: your overall score, with the parts it is made of.",
      "l:Where you are named: your questions against each engine. Open a tile to read the answer.",
      "l:Measured Score per engine: with its band and the number of answers behind it.",
      "l:Share of Voice: you beside the competitors you follow.",
      "l:Google figures: clicks, visits and AI referrals, once you connect your accounts.",
      "l:Fix first: the next fixes, in order of evidence.",
      "l:Did the changes work: the latest verdicts from Results.",
      "n:Visits from AI assistants are undercounted. Many arrive without a referrer, and Google Analytics shows them as Direct.",
    ],
  },
  {
    slug: "competitors",
    group: "Measure",
    title: "Competitors",
    about: "Who is named instead of you, and where they win.",
    body: ({ catalog }) => [
      "p:Follow the businesses that AI names for your questions. They are not always the ones you expect.",
      "h:What you see",
      "l:Share of Voice: how often each business is named, with its band and weekly trend.",
      "l:Where they win: the questions that name them and not you, with the stored answers.",
      "l:Topic gaps: subjects that their sites cover and yours does not.",
      `l:New pages: a daily check of their sitemaps, with an email when a page is new${catalog ? ` (${onPlans(catalog, "new_competitor_pages")})` : ""}.`,
      "h:Turn a gap into a task",
      "p:Choose Optimize beside a question or a topic. If you have a page for it, the task opens in Improve Pages. If you do not, it opens in Blog Writer.",
      "n:Keyword tables are not available yet. They need a search data provider that Kyro has not connected.",
    ],
  },
  {
    slug: "improve-pages",
    group: "Improve",
    title: "Improve Pages",
    about: "Diagnose a page, rewrite it and check the facts.",
    body: ({ catalog }) => [
      "p:Improve Pages shows what holds a page back for the questions you lose, and drafts the fix beside the original.",
      "h:From problem to fix",
      "s:Pick a page from the list. High priority comes first, and “Why this task” names the reason.",
      "s:Add the facts you want in the text, such as prices, opening hours or years of experience.",
      "s:Generate the rewrite. The cost in credits is shown first.",
      "s:Read each edit. Accept it, or reject it.",
      "s:Copy the HTML, download it, or open a GitHub pull request for your team to review.",
      "h:The fix order",
      "p:Fixes follow the strength of the evidence: access to the page first, then verified specifics, then a short answer at the top, and wording last.",
      "h:The fact guard",
      "p:Every number, quotation and claim must come from your site, from you, or from a source with its address. Anything else becomes a gap such as [ADD VERIFIED PRICE]. An edit that drops or contradicts a key point is rejected.",
      ...(catalog
        ? [`n:Rewrites are on ${onPlans(catalog, "improve_fixes")}. The diagnosis is free.`]
        : []),
    ],
  },
  {
    slug: "blog-writer",
    group: "Improve",
    title: "Blog Writer",
    about: "Articles for questions that no page of yours answers.",
    body: ({ catalog }) => [
      "p:Topics come from the questions where competitors are named and you are not, and from topic gaps.",
      "h:Write an article",
      "s:Pick a topic and check the brief: the questions it should answer, the language and the format.",
      "s:Add your facts first. They decide how specific the article can be.",
      "s:Generate the draft, or choose “Write my own” and use the editor for free.",
      "s:Fill every [ADD VERIFIED STAT] gap, and read the checks beside the text.",
      `s:Copy it or download it, and publish it yourself.${catalog ? ` GitHub pull requests for articles are on ${onPlans(catalog, "article_pull_request")}.` : ""}`,
      "h:Good to know",
      "l:Kyro does not search the web for facts. A fact from outside your site needs its source address from you.",
      "l:Kyro checks the text you write yourself, but never rewrites it.",
      "l:Discarding a draft before you copy or download it returns its credits, at most twice in 30 days.",
      ...(catalog
        ? [`n:Writing is on ${onPlans(catalog, "blog_writer")}. Other plans see the topics.`]
        : []),
    ],
  },
  {
    slug: "page-builder",
    group: "Improve",
    title: "Page Builder",
    about: "One page for each city or service, each with its own facts.",
    body: ({ catalog }) => [
      `p:Page Builder makes a set of similar pages, such as one for each city you serve.${catalog ? ` It is on ${onPlans(catalog, "page_builder")}.` : ""} Kyro never publishes the pages: you check them and add them to your site.`,
      "h:Build a set",
      'l:Pattern: Kyro proposes one when at least three of your questions differ only in a place, a service or an audience, such as "dentist in {city}".',
      "l:Template: the text that every page shares. Replace each [DESCRIBE …] with your own words.",
      "l:Rows: one row for each page, with real facts that the other rows do not have.",
      "l:Free checks: each page is compared with the others before you pay. Pages without their own facts are stopped or flagged.",
      "l:Writing: you see the credits before you confirm, and credits are charged only for pages delivered.",
      "l:Download: one ZIP with the pages, their addresses, a sitemap snippet and a list of what to finish.",
      "n:Many near-identical pages can harm your whole site in search. A few pages with real local facts are better than many thin ones.",
      "h:After you publish",
      "p:Confirm that the pages are live. Kyro then compares how often the questions of the pattern name you, before and after.",
    ],
  },
  {
    slug: "off-site",
    group: "Improve",
    title: "Off-Site",
    about: "Directories, Reddit threads and review sites that AI cites.",
    body: ({ catalog }) => [
      "p:Assistants often cite pages that you do not own. Off-Site shows which ones matter for your questions and prepares the text. You post everything yourself.",
      "h:Three kinds of work",
      "l:Citation gaps: directories, media and review sites that AI cites for others and not for you. Kyro drafts your listing.",
      "l:Reddit: threads that AI already cites for your questions. Kyro drafts a helpful reply that says who you are. It never opens Reddit: it only knows the threads from the citations.",
      "l:Reviews: the review sites that matter for you, with a message you can send to real customers. Never offer anything in return for a review.",
      "h:From draft to result",
      "s:Open a row. Kyro makes a draft from the facts on your site.",
      "s:Edit it until every check passes, then copy it.",
      "s:Post or send it yourself, and mark the row as done.",
      "s:The row becomes Verified when a later answer cites that source and names you.",
      ...(catalog
        ? [
            `n:Drafts use no credits. Drafts a month: ${perPlan(catalog, "offsite_drafts_month")}, with up to ${Math.max(...catalog.plans.map((p) => (p.limits as Record<string, number>).reddit_drafts_per_brand_day ?? 0))} Reddit drafts a day.`,
          ]
        : []),
    ],
  },
  {
    slug: "did-a-change-work",
    group: "Improve",
    title: "Results: did a change work?",
    about: "How Kyro decides between Helped, Unclear and Too early.",
    body: () => [
      "p:A better score after an edit does not prove that the edit worked. Answers vary, assistants change and competitors act too. So Kyro compares the pages you changed with similar pages you left alone.",
      "h:How to read a verdict",
      "l:Helped: the changed pages did clearly better. The whole 95% band is above zero.",
      "l:Unclear: the difference could be chance. This is a normal result, not a bad one.",
      "l:Too early: fewer than three weekly snapshots exist.",
      "h:Help the comparison",
      "l:Leave a few similar pages unchanged.",
      "l:Tell Kyro when a change is live.",
      "l:Wait at least three weeks before you judge it or change the page again.",
      "n:A verdict is what was observed after you published. It is not proof of cause. New articles and Off-Site work have no similar page to compare with, so they are shown as before and after only.",
    ],
  },
  {
    slug: "integrations",
    group: "Account",
    title: "Connections",
    about: "Google Search Console, Google Analytics and GitHub.",
    body: () => [
      "p:Connections are optional. Add them during setup or in Settings, Connections, and remove them there at any time.",
      "l:Google Search Console: clicks, impressions and searches. Read-only.",
      "l:Google Analytics: visits, channels, countries and visits from AI assistants. Read-only.",
      "l:GitHub: Kyro opens a pull request in the repository you choose. You review and merge it; Kyro never does.",
      "h:When you disconnect",
      "p:Kyro deletes its access at once. Imported history stays, unless you choose to delete it too.",
      "n:The two Google connections share one sign-in, so they are disconnected together.",
    ],
  },
  {
    slug: "weekly-email",
    group: "Account",
    title: "Emails and reports",
    about: "The weekly summary, the alerts and the monthly report.",
    body: ({ catalog }) => [
      "h:Weekly email",
      "p:Every Monday after 08:00 in your time zone, one short email for each brand: your scores with their bands, your top three fixes, new and lost sources, and the results of your changes.",
      ...(catalog ? [`p:Included on ${onPlans(catalog, "weekly_email")}.`] : []),
      "l:It says “up” or “down” only when the bands do not overlap. Otherwise it says “within noise” or “No visible change yet”.",
      "l:An engine without a complete week is marked “not updated”.",
      "l:A week without a measurement sends no email.",
      "h:Alerts",
      "l:Score change: an engine’s score moved beyond its band.",
      "l:Near a limit: 80% of your monthly credits, spot-checks or Off-Site drafts are used.",
      `l:New competitor page: a competitor you follow published something${catalog ? ` (${onPlans(catalog, "new_competitor_pages")})` : ""}.`,
      "h:Report",
      `p:Open the report from the dashboard and choose “Save as PDF”.${catalog ? ` It is on ${onPlans(catalog, "pdf_report")}, and ${onPlans(catalog, "white_label")} can remove Kyro’s name.` : ""} On the 1st of each month, Kyro emails you the link.`,
      "h:Turn emails off",
      "p:Use the switches in Settings, Notifications, or the one-click unsubscribe link in the email. Billing emails are always sent on a paid plan.",
    ],
  },
  {
    slug: "plans-and-credits",
    group: "Account",
    title: "Plans and billing",
    about: "What each plan includes, upgrades and cancelling.",
    body: plans,
  },
  {
    slug: "credits-and-limits",
    group: "Account",
    title: "Credits and limits",
    about: "What uses credits, and what never does.",
    body: credits,
  },
  {
    slug: "security-and-data",
    group: "Account",
    title: "Security and your data",
    about: "Two-factor sign-in, export and deletion.",
    body: () => [
      "h:Protect your account",
      "l:Two-factor sign-in: turn it on in Settings, Security & data, with any authenticator app.",
      "l:Sessions: see where you are signed in, and sign out everywhere else.",
      "h:Your data",
      "l:Export: download a copy of your account’s data.",
      "l:Delete a brand or the account: this removes the data for good and stops a paid plan. It cannot be undone.",
      "p:Kyro never sees your Google or GitHub password. The Privacy Policy explains what is stored and which providers process it.",
    ],
  },
  {
    slug: "best-results",
    group: "Guides",
    title: "Getting the best results",
    about: "A simple weekly routine for a small business.",
    body: () => [
      "h:Your first month",
      "s:Week 1: fix what stops assistants from reading your site. The Website Scan lists it.",
      "s:Week 2: choose the three questions that matter most, and improve the pages that should answer them.",
      "s:Week 3: close one citation gap, such as a missing directory listing.",
      "s:Week 4: read Results, and change only what had enough time.",
      "h:Write pages that get cited",
      "l:Answer the question in the first two sentences.",
      "l:Give real details: prices, areas, hours, qualifications and dates.",
      "l:Name the source of every statistic.",
      "l:Keep your name, address and phone number the same everywhere.",
      "h:Every week",
      "p:Ten minutes are enough. Read the Monday email, do the first fix on the list, and mark it as live.",
    ],
  },
  {
    slug: "limits",
    group: "Guides",
    title: "Troubleshooting",
    about: "Common messages, and what to do about them.",
    body: () => [
      "l:“Not measured yet”: the first answers have not arrived. Check that your email is confirmed and setup is complete.",
      "l:“No visible change yet”: nothing clear has moved. Wait for more weekly measurements.",
      "l:“Not updated”: that engine did not answer this week. The others are not affected, and Kyro asks again.",
      "l:Low readiness on a good site: open the Website Scan and look for pages that could not be read.",
      "l:Different scores between engines: each one uses other sources. Read its answers to see which.",
      "l:Google shows no data: check that you chose the right property. The first import can take an hour.",
      "l:A rewrite failed: your credits are released, so you can try again.",
      "h:Still stuck?",
      "p:The Help page in the app sends your question to the Kyro team and shows the answer there.",
    ],
  },
  {
    slug: "faq",
    group: "Guides",
    title: "FAQ",
    about: "Payments, promises and languages.",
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
        `p:Yes, through Safepay with a card, JazzCash, Easypaisa or Raast.${rupees ? ` ${rupees} a month.` : ""} You pay one period at a time, and Kyro reminds you before it ends.`,
        "h:Can I pay in dollars?",
        "p:Yes, by card through Stripe, monthly or yearly.",
        ...(catalog?.test_mode ? ["n:Payments are in test mode. No real money is taken yet."] : []),
        "h:Can you promise more customers?",
        "p:No. Kyro shows what was observed after a fix, and says so when nothing clear has moved.",
        "h:Does Kyro publish anything for me?",
        "p:No. Kyro drafts, and you decide.",
        "h:Which languages does it write?",
        "p:English, Urdu and Roman Urdu. The screens are in English.",
        "h:Does it work with WordPress or Wix?",
        "p:Yes. Kyro only needs a public website. Copy the improved text into your editor.",
      ];
    },
  },
];

export const docBySlug = (slug: string) => DOCS.find((d) => d.slug === slug);
