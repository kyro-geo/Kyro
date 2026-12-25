import { GoogleSection } from "@/app/dashboard/google";
import { DashboardView } from "@/app/dashboard/view";
import { ChangesSummary } from "@/app/results/view";
import shell from "@/components/shell.module.css";
import { ThemeButton } from "@/components/theme-button";
import type {
  Brand,
  ChangeResults,
  EngineScore,
  GoogleStatus,
  GoogleSummary,
  Result,
  ShareOfVoice,
  SiteReadiness,
  Visibility,
} from "@/lib/api";

import { Icon } from "./icons";

// Made-up numbers for a made-up business, the same for every theme.
const NOW = "2026-12-25T09:00:00Z";
const WEEK = "2026-12-21";
const LAST = "2026-12-14";

const brand = {
  id: "sample",
  name: "Example Dental",
  domain: "example-dental.example",
  city: "Lahore",
  country: "PK",
  crawl: null,
} as Brand;

const engine = (
  id: string,
  name: string,
  [measured, low, high, mentions]: [number, number, number, number],
  before: [number, number, number],
): EngineScore => ({
  engine: id,
  engine_name: name,
  week: WEEK,
  measured,
  low,
  high,
  answers: 10,
  mentions,
  model_id: "sample-model",
  previous_model_id: "sample-model",
  previous: { week: LAST, measured: before[0], low: before[1], high: before[2] },
  change: "within_noise",
  computed_at: NOW,
  progress: {
    questions: 10,
    waiting: 0,
    lost: 0,
    failed: 0,
    unread: 0,
    answered: 10,
    failure_codes: [],
  },
});

const scores = [
  engine("chatgpt", "ChatGPT", [52, 38, 66, 5], [45, 31, 60]),
  engine("gemini", "Gemini", [24, 12, 40, 2], [27, 14, 43]),
  engine("perplexity", "Perplexity", [61, 46, 75, 6], [55, 40, 70]),
];

const visibility: Visibility = {
  index: { week: WEEK, value: 48, low: 40, high: 57 },
  measured: 46,
  readiness: 52,
  google: null,
  weights: { measured: 0.5, readiness: 0.35, google: 0.15 },
  missing: ["google"],
  engines: ["ChatGPT", "Gemini", "Perplexity"],
  left_out: [],
  previous: { week: LAST, value: 44, low: 35, high: 53 },
  change: "within_noise",
  computed_at: NOW,
};

const check = (category: string, label: string, points: number, max: number, detail: string) => ({
  id: label,
  category,
  label,
  points,
  max_points: max,
  detail,
});
const readiness: SiteReadiness = {
  score: 52,
  band: "foundation",
  pages_read: 24,
  computed_at: NOW,
  checks: [
    check("content", "Clear page text", 20, 25, "Most pages say what they are about."),
    check(
      "relevance",
      "Pages answer your questions",
      10,
      25,
      "4 of 10 questions have a closely related passage on the pages read.",
    ),
    check(
      "entity",
      "Name on the home page",
      14,
      20,
      "The title names the business. The main heading does not.",
    ),
    check(
      "faq",
      "Questions and answers",
      0,
      15,
      "No questions with answers were found on the pages read.",
    ),
    check("access", "Structured data", 8, 15, "Found, without an address."),
  ],
};

const voice = (
  id: string | null,
  name: string,
  k: number,
  low: number,
  high: number,
  rank: number,
) => {
  const point = { week: WEEK, k, n: 30, share: k / 30, low, high };
  return {
    competitor_id: id,
    name,
    is_own: id === null,
    series: [point],
    current: point,
    change_points: null,
    change: null,
    rank,
    rank_within_noise: true,
  };
};
const businesses = [
  voice("a", "Smile Studio", 17, 0.39, 0.73, 1),
  voice(null, "Example Dental", 13, 0.27, 0.61, 2),
  voice("b", "Pearl Dental Care", 9, 0.17, 0.48, 3),
];
const sov = {
  engine: "all",
  engines: ["chatgpt", "gemini", "perplexity"],
  weeks: [WEEK],
  counted: ["chatgpt", "gemini", "perplexity"],
  earlier_left_out: false,
  questions_left_out: 0,
  businesses,
  leader: businesses[0],
  leader_within_noise: true,
  markers: [],
  data_as_of: NOW,
} as unknown as ShareOfVoice;

const QUESTIONS: [string, number | null][] = [
  ["What are the best dentists in Lahore?", 2],
  ["Can you recommend dentists in Lahore?", 1],
  ["Which dentists in Lahore have good reviews?", 3],
  ["Which dentists in Lahore are the most trusted?", null],
  ["Which dentists in Lahore are good and affordable?", null],
  ["How do I choose between dentists in Lahore?", null],
  ["How much do dentists in Lahore charge?", null],
  ["Which dentists in Lahore can help me quickly?", 2],
  ["What are the top rated dentists in Lahore right now?", 2],
  ["Which dentists in Lahore do people recommend, and why?", null],
];
const results = QUESTIONS.map(([question, rank], i) => ({
  prompt_id: String(i),
  question,
  funnel_stage: null,
  is_branded: false,
  engine: "chatgpt",
  run_no: 1,
  status: "succeeded",
  read: true,
  error_code: null,
  answer: "Sample answer.",
  answered_at: NOW,
  model_id: "sample-model",
  mentioned: rank !== null,
  rank,
  sentiment: null,
  businesses: [],
  sources: [],
})) as Result[];

const change = (id: string, title: string, verdict: string) => ({
  change_set_id: id,
  title,
  url: "https://example-dental.example/",
  verdict,
});
const changes = {
  changes: [
    change("1", "Teeth whitening page", "helped"),
    change("2", "Fees page", "unclear"),
    change("3", "Opening hours", "too_early"),
  ],
  counts: {},
  test_weeks: 3,
  method: "",
} as unknown as ChangeResults;

const days = (values: number[]) =>
  values.map((value, i) => ({
    date: new Date(Date.UTC(2026, 10, 25 + i)).toISOString().slice(0, 10),
    value,
  }));
const AI = [
  0, 1, 0, 2, 1, 0, 1, 3, 1, 2, 0, 2, 3, 1, 2, 4, 2, 1, 3, 2, 4, 3, 2, 5, 3, 2, 4, 5, 3, 4,
];
const CLICKS = AI.map((v, i) => 9 + v + (i % 7 < 5 ? 4 : 0));
const total = (values: number[]) => values.reduce((sum, v) => sum + v, 0);
const period = { property_name: null, start: "2026-11-25", as_of: "2026-12-24" };
const google = {
  status: { available: true, allowed: true, connections: [] } as GoogleStatus,
  summary: {
    ga4: {
      ...period,
      sessions: 1635,
      ai_sessions: total(AI),
      daily_sessions: [],
      daily_ai_sessions: days(AI),
      channels: [
        { name: "Organic Search", value: 960 },
        { name: "Direct", value: 480 },
        { name: "Referral", value: 129 },
        { name: "AI Assistant", value: total(AI) },
      ],
      ai_sources: [
        { name: "ChatGPT", value: 41 },
        { name: "Perplexity", value: total(AI) - 41 },
      ],
    },
    gsc: {
      ...period,
      clicks: total(CLICKS),
      impressions: 12000,
      daily_clicks: days(CLICKS),
      daily_impressions: [],
      countries: [
        { code: "PK", clicks: total(CLICKS) - 31, impressions: 11200 },
        { code: "AE", clicks: 31, impressions: 800 },
      ],
    },
  } as unknown as GoogleSummary,
  lock: null,
};

const SCREENS = [
  "Dashboard",
  "Website Scan",
  "AI Queries",
  "Competitors",
  "Improve Pages",
  "Results",
  "Blog Writer",
  "Page Builder",
  "Off-Site",
];

/** The app's frame and dashboard as they are, with sample data in place of the API's. */
export function Dashboard() {
  const link = (name: string) => (
    <a key={name} href="#dashboard" aria-current={name === "Dashboard" ? "page" : undefined}>
      <span aria-hidden="true">
        <Icon name={name} />
      </span>
      {name}
      {name === "Page Builder" && (
        <span className={shell.lock}>
          <Icon name="lock" size={15} />
          <span className="hidden-text">Needs Pro</span>
        </span>
      )}
    </a>
  );
  const others = ["Landing page", "Settings", "Help"].map(link);
  return (
    <div className={shell.shell} id="dashboard">
      <aside className={shell.sidebar}>
        <p className={shell.logo}>
          <span aria-hidden="true">K</span> Kyro
        </p>
        <nav aria-label="Main">
          {SCREENS.map(link)}
          <p className={shell.group}>Public site</p>
          {others}
        </nav>
      </aside>
      <div className={shell.body}>
        <header className={shell.top}>
          <details className={shell.phoneNav}>
            <summary aria-label="Menu">
              <svg viewBox="0 0 24 24" width="20" stroke="currentColor" strokeWidth="1.8">
                <path d="M4 7h16M4 12h16M4 17h16" />
              </svg>
            </summary>
            <nav aria-label="Main, small screens">
              {SCREENS.map(link)}
              {others}
            </nav>
          </details>
          <div className={shell.brand}>
            <strong>Example Dental</strong>
            <small>Lahore, Pakistan · sample data</small>
          </div>
          <div className={shell.tools}>
            <a className={`tag ${shell.plan}`} href="#dashboard">
              Starter plan
            </a>
            <ThemeButton />
          </div>
        </header>
        <main className={shell.content}>
          <DashboardView
            brand={brand}
            scores={scores}
            visibility={visibility}
            sov={sov}
            results={results}
            readiness={readiness}
            engine={{ name: "ChatGPT" }}
            weekly
            googleCards={<GoogleSection part="cards" {...google} />}
            googleChannels={<GoogleSection part="channels" {...google} />}
            googleDetails={<GoogleSection part="details" {...google} />}
            changes={<ChangesSummary results={changes} />}
            actions={
              <a className="button" href="#dashboard">
                Export PDF
              </a>
            }
          />
        </main>
      </div>
    </div>
  );
}
