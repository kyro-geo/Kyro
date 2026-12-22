/**
 * The Learn GEO blog (FR-9.7). Text from inputs/Kyro_product.html, dated on the day it was published
 * here (D-082). Blocks: "p:" paragraph, "h:" heading, "l:" list item.
 */
export type Article = {
  slug: string;
  category: string;
  title: string;
  published: string;
  minutes: number;
  excerpt: string;
  body: string[];
};

const PUBLISHED = "2026-12-23";

export const ARTICLES: Article[] = [
  {
    slug: "why-ai-names-your-competitor-and-not-you",
    category: "Strategies",
    title: "Why AI names your competitor and not you",
    published: PUBLISHED,
    minutes: 6,
    excerpt:
      "When a buyer asks for a recommendation, AI picks from pages it can read and trust. Here is what usually separates the named from the missing.",
    body: [
      "p:Assistants such as ChatGPT, Gemini and Perplexity answer from sources they can reach and understand. When a competitor is named and you are not, the cause is rarely the quality of your service. It is usually what your website says, how clearly it says it, and where else your business is mentioned.",
      "h:Three gaps that show up again and again",
      "l:The question is not answered on your site. If buyers ask about fees, timelines or coverage and your pages stay general, a competitor with a direct answer is easier to cite.",
      "l:The page is hard for a machine to read: missing headings, no structured data, or content that only appears after scripts run.",
      "l:Directories and review pages that AI trusts list your competitor and not you.",
      "h:What to do first",
      "p:None of these can be fixed by guessing. List the questions your buyers ask, check which ones name you, and compare your pages with the ones that are cited. Fix the answer first, then the structure, then the places you are listed.",
    ],
  },
  {
    slug: "how-to-read-an-ai-visibility-score-with",
    category: "Standards",
    title: "How to read an AI visibility score with confidence bands",
    published: PUBLISHED,
    minutes: 5,
    excerpt:
      "AI answers vary from run to run. A single percentage can mislead you, so every Kyro score comes with a range.",
    body: [
      "p:Ask the same question to an AI assistant twice and the answer can change. That means a score built on a handful of answers can move a lot by chance alone. A confidence band shows how much room the number has.",
      "h:What the band tells you",
      "p:Kyro uses a 95% Wilson interval. If your brand appeared in 9 of 30 answers, the score is 30%, but the band is much wider than a single point. With more answers the band narrows. When two bands overlap, you cannot say the score really changed.",
      "h:Why this matters for decisions",
      "p:That is why Kyro flags a change only when a new band does not overlap the previous one, and shows “No visible change yet” when nothing clear has moved. It is a more honest signal than a number that jumps up and down.",
    ],
  },
  {
    slug: "schema-markup-that-ai-can-actually-use-a",
    category: "Guides",
    title: "Schema markup that AI can actually use: a plain checklist",
    published: PUBLISHED,
    minutes: 7,
    excerpt:
      "Structured data helps machines understand who you are and what you offer. Start with the few types that matter for a local business.",
    body: [
      "p:Structured data, usually written as JSON-LD, tells machines what a page is about in a format they do not have to guess. It does not guarantee that an assistant will cite you, but it removes ambiguity about your name, services and location.",
      "h:Start with these",
      "l:Organization or LocalBusiness on your home and contact pages, with your name, address and contact details.",
      "l:FAQPage on pages that really contain questions and answers.",
      "l:Article on blog posts, with a real author and date.",
      "p:Every field should match what is visible on the page. Validate the markup before you publish it, and never add facts you cannot support. Kyro builds these blocks only from content that already appears on the page, and leaves placeholders such as [ADD VERIFIED DATE] where it has no evidence.",
    ],
  },
  {
    slug: "which-questions-should-you-track-choosing-ai-queries",
    category: "Measurement",
    title: "Which questions should you track? Choosing AI queries that match real buyers",
    published: PUBLISHED,
    minutes: 6,
    excerpt:
      "The score is only as useful as the questions behind it. How to pick a set that reflects how people really ask.",
    body: [
      "p:A visibility score answers one narrow question: how often are you named when these specific questions are asked. If the questions are wrong, the score is accurate and still useless.",
      "h:Write them the way buyers talk",
      "p:Use full sentences, not keywords. “Which CRM is best for a five-person agency?” behaves differently from “best CRM”. Group questions by topic so you can see which area is weak.",
      "h:Keep branded questions out of the score",
      "p:If the question already contains your name, the answer will usually contain it too. Kyro keeps branded questions separate so they do not inflate the number.",
      "h:Keep the set stable",
      "p:Changing the questions every week makes trends meaningless. Add new topics over time, but keep a core set you measure the same way every time.",
    ],
  },
  {
    slug: "the-fact-guard-how-kyro-stops-invented-numbers",
    category: "Product",
    title: "The fact guard: how Kyro stops invented numbers in AI-written pages",
    published: PUBLISHED,
    minutes: 5,
    excerpt:
      "Generated copy is dangerous when it states things you never said. Here is the check every rewrite goes through.",
    body: [
      "p:Language models are happy to write a confident price, a year founded or a customer count that nobody supplied. On a business website, that is worse than saying nothing.",
      "h:How the check works",
      "p:Before a rewrite is shown, Kyro compares every number, name and claim with the facts found on your site or given by you. Anything it cannot support is replaced with a visible placeholder such as [ADD VERIFIED PRICE].",
      "h:Why placeholders, not guesses",
      "p:A placeholder makes the gap obvious and forces a human decision. You fill it in with the real fact, or you leave the sentence out. Kyro also never publishes for you, so nothing goes live without you looking at it.",
    ],
  },
  {
    slug: "off-site-mentions-where-ai-looks-besides-your",
    category: "Strategies",
    title: "Off-site mentions: where AI looks besides your website",
    published: PUBLISHED,
    minutes: 6,
    excerpt:
      "Directories, reviews and community threads shape what assistants say about you. What to work on, and what to leave alone.",
    body: [
      "p:Assistants often lean on third-party pages: directories, comparison articles, review sites and public discussions. A strong website helps, but a missing or inconsistent listing elsewhere can still keep you out of answers.",
      "h:What helps",
      "l:Consistent name, address and description across the places you are listed.",
      "l:Real reviews from real customers on the platforms your buyers use.",
      "l:Useful, honest answers in community threads where you can add something.",
      "h:What to avoid",
      "p:Fake reviews, hidden self-promotion and automated posting. They break platform rules and damage trust. Kyro prepares drafts and shows where you are missing, and it never posts or submits anything for you.",
    ],
  },
  {
    slug: "write-faq-answers-an-assistant-can-quote",
    category: "Guides",
    title: "Write FAQ answers an assistant can quote",
    published: PUBLISHED,
    minutes: 5,
    excerpt: "Short, direct, self-contained answers get reused. A simple pattern for writing them.",
    body: [
      "p:An assistant that wants to answer a question looks for a passage that answers it cleanly. Long introductions and vague wording make a passage harder to reuse.",
      "h:A pattern that works",
      "l:Put the question as a heading, written the way a buyer would ask it.",
      "l:Answer in the first sentence, then add detail after it.",
      "l:Use specific facts you can stand behind: prices, hours, areas served, timelines.",
      "l:Keep each answer self-contained so it still makes sense when quoted alone.",
      "p:Mark the section up as FAQPage only when the questions and answers are actually visible on the page.",
    ],
  },
  {
    slug: "connecting-search-console-and-analytics-what-ai-traffic",
    category: "Measurement",
    title: "Connecting Search Console and Analytics: what AI traffic can and cannot show",
    published: PUBLISHED,
    minutes: 6,
    excerpt:
      "Your own accounts add Google clicks and referral data. What they prove, and what they leave out.",
    body: [
      "p:When you connect Google Search Console and Google Analytics, Kyro can show Google clicks and impressions, and visits that arrive from known AI referral sources. That is data from your own accounts, so it is labelled that way.",
      "h:What it can show",
      "l:Google clicks before and after a fix.",
      "l:Visits coming from AI assistants that pass a referrer.",
      "h:What it cannot show",
      "p:Many people read an answer in an assistant and visit later by typing your name, so some influence appears as direct or branded traffic. Treat AI traffic numbers as a floor, not a total.",
    ],
  },
  {
    slug: "readiness-checks-what-kyro-looks-at-before-any",
    category: "Product",
    title: "Readiness checks: what Kyro looks at before any AI call",
    published: PUBLISHED,
    minutes: 5,
    excerpt: "Checks in five parts, run on your own pages with no AI calls and no cost to you.",
    body: [
      "p:Before Kyro asks any assistant a question, it reads your site. These readiness checks cost nothing to run and already point to many fixes.",
      "h:The five parts",
      "l:Content quality: is the page substantive and clear.",
      "l:Relevance: does it answer the questions your buyers ask.",
      "l:Brand clarity: is it obvious who you are, what you do and where.",
      "l:FAQ coverage: are common questions answered directly.",
      "l:Access: can machines and AI search robots read the page, and is its structured data present and valid.",
      "p:Readiness is one of the three parts of the Combined Visibility Index (the weights are in the Documentation). It tells you whether your site is easy to use, and the measured part tells you whether that has translated into being named.",
    ],
  },
];

export const CATEGORIES = ["All", ...new Set(ARTICLES.map((a) => a.category))];

export const articleBySlug = (slug: string) => ARTICLES.find((a) => a.slug === slug);
