import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { CompetitorsView } from "@/app/competitors/view";
import type {
  Brand,
  CompetitorList,
  Keywords,
  ShareOfVoice,
  TopicGaps,
  WhereTheyWin,
} from "@/lib/api";
import { changeText, percent, scaleTop, weekLabel } from "@/lib/competitors";

vi.mock("@/app/competitors/actions", () => ({
  addCompetitor: vi.fn(),
  removeCompetitor: vi.fn(),
  rejectSuggestion: vi.fn(),
  refreshSection: vi.fn(),
  coverPage: vi.fn(),
  optimizeGap: vi.fn(),
  optimizeKeyword: vi.fn(),
  setTaskStatus: vi.fn(),
}));

const brand = { id: "b", name: "Zafar & Co.", domain: "a.example", crawl: null } as Brand;
const keys = { competitors: "k1", voice: "k2", gaps: "k3" };
const point = (week: string, k: number, n: number, low: number, high: number) => ({
  week,
  k,
  n,
  share: k / n,
  low,
  high,
});
// FR-3.2's fixture, the last two weeks: You 22% then 24%, Lahore Tax Advisors 28% then 28%.
const sov: ShareOfVoice = {
  engine: "all",
  engines: ["all", "chatgpt", "gemini"],
  weeks: ["2026-12-07", "2026-12-14"],
  counted: ["chatgpt", "gemini"],
  earlier_left_out: false,
  questions_left_out: 0,
  businesses: [
    {
      competitor_id: null,
      name: "Zafar & Co.",
      is_own: true,
      series: [point("2026-12-07", 11, 50, 0.13, 0.35), point("2026-12-14", 12, 50, 0.143, 0.374)],
      current: point("2026-12-14", 12, 50, 0.143, 0.374),
      change_points: 8,
      change: "within_noise",
      rank: 2,
      rank_within_noise: true,
    },
    {
      competitor_id: "c1",
      name: "Lahore Tax Advisors",
      is_own: false,
      series: [point("2026-12-07", 14, 50, 0.18, 0.42), point("2026-12-14", 14, 50, 0.18, 0.42)],
      current: point("2026-12-14", 14, 50, 0.18, 0.42),
      change_points: -2,
      change: "within_noise",
      rank: 1,
      rank_within_noise: true,
    },
  ],
  leader: null,
  leader_within_noise: true,
  markers: [],
  data_as_of: "2026-12-14T10:00:00Z",
};
sov.leader = sov.businesses[1]!;
const competitors: CompetitorList = {
  competitors: [
    {
      id: "c1",
      name: "Lahore Tax Advisors",
      domain: "lta.example",
      aliases: [],
      source: "user",
      crawl: { status: "succeeded", error_code: null, pages_read: 12, finished_at: null },
    },
  ],
  suggestions: [{ name: "Al-Rehman Financial", answers: 4 }],
  limit: 2,
  answers: 50,
};
const wins: WhereTheyWin = {
  engine: "all",
  week: "2026-12-14",
  wins: [
    {
      prompt_id: "p1",
      question: "best tax advisor in Lahore",
      competitors: ["Lahore Tax Advisors"],
      engines: ["chatgpt"],
    },
  ],
};
const gaps: TopicGaps = {
  state: "counted",
  own_pages: 5,
  competitor_pages: 12,
  gaps: [
    {
      id: "g1",
      topic: "Payroll Services",
      competitors: ["Lahore Tax Advisors"],
      pages: ["https://lta.example/payroll"],
      coverage: "none",
      nearest_page: null,
      task_id: null,
      status: null,
    },
  ],
  data_as_of: "2026-12-14T10:00:00Z",
};

const offTable: Keywords = {
  kind: "opportunity",
  state: "provider_off",
  rows: [],
  total: 0,
  plan_limit: 10,
  locked: 0,
  source: "Estimate from DataForSEO. Data cached for 7 days.",
  estimate: true,
  data_as_of: null,
};
const opportunities: Keywords = {
  ...offTable,
  state: "ready",
  rows: [
    {
      keyword: "tax consultant lahore",
      volume: 1900,
      intent: "commercial",
      competitor: "Lahore Tax Advisors",
      their_position: 3,
      our_position: null,
      url: null,
      task_id: null,
      status: null,
    },
  ],
  total: 13,
  locked: 3,
  data_as_of: "2026-12-14T10:00:00Z",
};
const keywords = {
  opportunity: offTable,
  improvement: { ...offTable, kind: "improvement", state: "connect_search_console" } as Keywords,
  filters: { o_top: null, o_q: "", i_top: null, i_q: "" },
};

const show = (changes: Partial<Parameters<typeof CompetitorsView>[0]> = {}) =>
  render(
    <CompetitorsView
      brand={brand}
      planName="Starter"
      competitors={competitors}
      sov={sov}
      wins={wins}
      gaps={gaps}
      keywords={keywords}
      newPages={{ id: "pro", name: "Pro" }}
      engine="all"
      showCompleted={false}
      keys={keys}
      {...changes}
    />,
  );

afterEach(cleanup);

describe("Share of Voice words", () => {
  it("rounds half up and calls overlapping changes noise", () => {
    expect(percent(0.245)).toBe(25);
    expect(changeText(8, "within_noise")).toBe("+8 pts, within noise");
    expect(changeText(-1, "down")).toBe("−1 pt");
    expect(changeText(0, "within_noise")).toBe("no change");
    expect(changeText(null, null)).toBeNull();
    expect(scaleTop([0.374, 0.42])).toBe(0.5);
    expect(weekLabel("2026-12-14")).toBe("14 Dec");
  });
});

describe("Competitors screen", () => {
  it("shows the FT-102 numbers from the API, with their bands and source", () => {
    show();
    expect(screen.getAllByText("24%").length).toBeGreaterThan(0);
    expect(screen.getByText(/▲ 8 pts in 2 weeks · within noise/)).toBeTruthy();
    expect(screen.getByText(/#2/)).toBeTruthy();
    expect(
      screen.getByLabelText(/Zafar & Co.: 24%, 12 of 50 answers, 95% band 14 to 37%/),
    ).toBeTruthy();
    expect(screen.getByText(/1 of 2 on Starter/)).toBeTruthy();
    expect(screen.getByText("best tax advisor in Lahore")).toBeTruthy();
    expect(screen.getByText(/share of 50 tracked answers/)).toBeTruthy();
    expect(screen.getByText(/data as of 14 Dec 2026/)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Optimize: Payroll Services" })).toBeTruthy();
  });

  it("says not measured yet instead of showing a number", () => {
    show({
      sov: { ...sov, weeks: [], businesses: [], leader: null, data_as_of: null },
      wins: { engine: "all", week: null, wins: [] },
    });
    expect(screen.getAllByText(/Not measured yet/).length).toBe(2);
    expect(screen.queryByText(/%$/)).toBeNull();
  });

  it("waits for a second week before drawing a trend", () => {
    show({ sov: { ...sov, weeks: ["2026-12-14"] } });
    expect(screen.getByText("Trend appears after the second weekly snapshot.")).toBeTruthy();
  });

  it("shows errors per section and a lock for topic gaps", () => {
    show({ competitors: "error", gaps: { id: "pro", name: "Pro" } });
    expect(screen.getAllByText(/could not load this section/).length).toBe(1);
    expect(screen.getByText(/Topic gaps start on Pro/)).toBeTruthy();
  });

  it("explains too few pages and hides completed gaps", () => {
    show({ gaps: { ...gaps, state: "too_few_pages", gaps: [] } });
    expect(screen.getByText(/Too few pages to compare topics/)).toBeTruthy();
    cleanup();
    show({ gaps: { ...gaps, gaps: [{ ...gaps.gaps[0]!, task_id: "t", status: "done" }] } });
    expect(screen.queryByText("Payroll Services")).toBeNull();
    expect(screen.getByText("Show completed (1)")).toBeTruthy();
  });

  it("hides keyword estimates while the provider is off", () => {
    show();
    expect(screen.getByText(/shows nothing rather than guesses/)).toBeTruthy();
    expect(screen.getByRole("link", { name: "Connect Search Console" })).toBeTruthy();
  });

  it("labels keyword volumes as estimates and locks rows beyond the plan", () => {
    show({ keywords: { ...keywords, opportunity: opportunities } });
    expect(screen.getByText("Volume (estimate)")).toBeTruthy();
    expect(screen.getByText("1,900")).toBeTruthy();
    expect(screen.getByText(/3 more keywords: your plan shows 10/)).toBeTruthy();
    expect(screen.getByText(/Estimate from DataForSEO/)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Optimize: tax consultant lahore" })).toBeTruthy();
    expect(screen.getByRole("link", { name: "All (13)" })).toBeTruthy();
    expect(screen.getByText(/Showing 1 of 13/)).toBeTruthy();
  });

  it("locks keyword tables on Free", () => {
    show({ keywords: { ...keywords, opportunity: { id: "starter", name: "Starter" } } });
    expect(screen.getByText(/Keyword tables start on Starter/)).toBeTruthy();
  });

  it("locks new competitor pages below Pro and lists them on Pro", () => {
    show();
    expect(screen.getByText(/New competitor page alerts start on Pro/)).toBeTruthy();
    cleanup();
    show({
      newPages: {
        pages: [
          {
            url: "https://lta.example/new-service",
            competitor: "Lahore Tax Advisors",
            first_seen_at: "2026-12-20T06:00:00Z",
            topic: "New service",
          },
        ],
        sitemaps: [
          {
            competitor: "Lahore Tax Advisors",
            status: "succeeded",
            reason: null,
            checked_at: "2026-12-20T06:00:00Z",
          },
          {
            competitor: "Tariq & Associates",
            status: "skipped",
            reason: "No sitemap was found.",
            checked_at: "2026-12-20T06:00:00Z",
          },
        ],
        data_as_of: "2026-12-20T06:00:00Z",
      },
    });
    expect(screen.getByRole("link", { name: "New service" }).getAttribute("href")).toBe(
      "https://lta.example/new-service",
    );
    expect(screen.getByRole("button", { name: "Cover this topic: New service" })).toBeTruthy();
    expect(screen.getByText(/Tariq & Associates: No sitemap was found/)).toBeTruthy();
    expect(screen.getByText(/not proof that AI assistants will cite it/)).toBeTruthy();
  });
});
