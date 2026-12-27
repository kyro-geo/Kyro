import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { OffsiteView } from "@/app/offsite/view";
import type {
  Brand,
  CitationGaps,
  OffsiteAllowance,
  OffsiteChanges,
  OffsiteDraft,
  OffsiteSummary,
  RedditPanel,
  Reviews,
} from "@/lib/api";

const actions = vi.hoisted(() => ({
  setGapStatus: vi.fn(),
  createDraft: vi.fn(),
  editDraft: vi.fn(),
  setThreadStatus: vi.fn(),
  setReviewStatus: vi.fn(),
  refreshOffsite: vi.fn(),
}));
vi.mock("@/app/offsite/actions", () => actions);

const brand = { id: "b", name: "Zafar & Co.", domain: "a.example", crawl: null } as Brand;
const row: CitationGaps["rows"][number] = {
  source: "icap-directory.example",
  kind: "directory",
  example_url: "https://icap-directory.example/firms",
  example_title: "ICAP firm directory",
  cited_for: ["Lahore Tax Advisors"],
  prompts_affected: 6,
  questions: ["best chartered accountant in Lahore"],
  engines: ["chatgpt", "perplexity"],
  priority: "high",
  status: "open",
  task_id: null,
  current: true,
};
const gaps: CitationGaps = {
  week: "2026-12-14",
  tracked_answers: 50,
  rows: [row],
  shown_limit: null,
  more_locked: 0,
  required_plan: null,
  data_as_of: "2026-12-15T10:00:00Z",
};

const allowance: OffsiteAllowance = {
  drafts_limit: 30,
  drafts_used: 0,
  period_start: "2026-12-01",
  required_plan: null,
  required_plan_name: null,
};
const noReddit: RedditPanel = {
  week: "2026-12-14",
  tracked_answers: 50,
  subreddits: [],
  threads: [],
  more_locked: 0,
  data_as_of: "2026-12-15T10:00:00Z",
};
const noReviews: Reviews = {
  week: "2026-12-14",
  tracked_answers: 50,
  rows: [],
  more_locked: 0,
  data_as_of: "2026-12-15T10:00:00Z",
};
const summary: OffsiteSummary = {
  gaps_open: 1,
  threads_cited: 0,
  actions: 4,
  done_or_verified: 1,
  percent_done: 25,
  data_as_of: "2026-12-15T10:00:00Z",
};
const oneWeek: OffsiteChanges = {
  week: "2026-12-14",
  previous_week: null,
  new: [],
  lost: [],
  data_as_of: "2026-12-15T10:00:00Z",
};
const base = {
  brand,
  gaps,
  allowance,
  draftLock: null,
  reddit: noReddit,
  reviews: noReviews,
  summary,
  changes: oneWeek,
};
const draft: OffsiteDraft = {
  id: "d1",
  kind: "listing",
  target: row.source,
  language: "en",
  body: "Business name: Zafar & Co.\nPhone: [ADD PHONE]",
  checks: [
    { id: "facts", label: "Only facts from your evidence", passed: true, detail: null },
    { id: "claims", label: "No unsupported claims", passed: true, detail: null },
    { id: "placeholders", label: "No placeholders left to fill", passed: false, detail: "1 left" },
  ],
  ready: false,
  reused: false,
  allowance: { ...allowance, drafts_used: 1 },
};

afterEach(cleanup);

describe("Off-Site citation gaps", () => {
  it("shows the stored row, its source and the banner date", () => {
    render(<OffsiteView {...base} />);
    expect(screen.getByText(/data as of 15 Dec 2026/)).toBeTruthy();
    expect(screen.getByText("ICAP firm directory")).toBeTruthy();
    expect(screen.getByRole("cell", { name: "6" })).toBeTruthy();
    expect(screen.getByText("ChatGPT, Perplexity")).toBeTruthy();
    expect(screen.getByRole("link", { name: /Get listed: icap/ }).getAttribute("href")).toBe(
      "/offsite?gap=icap-directory.example#workspace",
    );
    // Kyro never submits for the owner: there is no submit or post action.
    expect(screen.queryByRole("button", { name: /^(Submit|Post|Send)/ })).toBeNull();
  });

  it("says not measured yet before any answer, never a zero", () => {
    render(<OffsiteView {...base} gaps={{ ...gaps, week: null, rows: [], data_as_of: null }} />);
    expect(screen.getByText(/not measured yet/)).toBeTruthy();
    expect(screen.getByText(/appear after the first AI answers/)).toBeTruthy();
  });

  it("locks the rest on Free", () => {
    render(
      <OffsiteView
        {...base}
        gaps={{ ...gaps, shown_limit: 3, more_locked: 2, required_plan: "starter" }}
        draftLock={{ id: "starter", name: "Starter" }}
        open="icap-directory.example"
      />,
    );
    expect(screen.getByText(/2 more citation gaps and drafting start on a paid plan/)).toBeTruthy();
    // Drafting is locked: the button leads to the plans, and no workspace opens.
    expect(screen.getByRole("link", { name: /Get listed. Needs Starter/ })).toBeTruthy();
    expect(screen.queryByRole("region", { name: /Listing workspace/ })).toBeNull();
    expect(actions.createDraft).not.toHaveBeenCalled();
  });

  it("shows an error, not an empty table, when loading fails", () => {
    render(<OffsiteView {...base} gaps="error" />);
    expect(screen.getByText(/could not load this section/)).toBeTruthy();
  });

  it("opens the listing workspace with its checks, and Copy waits for them", async () => {
    actions.createDraft.mockResolvedValue({ draft });
    render(<OffsiteView {...base} open="icap-directory.example" />);
    const box = await screen.findByLabelText(/Draft \(built only from facts on your site\)/);
    expect((box as HTMLTextAreaElement).value).toContain("[ADD PHONE]");
    // The button that opened the workspace asked for it, once.
    expect(actions.createDraft).toHaveBeenCalledTimes(1);
    expect(actions.createDraft).toHaveBeenCalledWith("b", "gap", "icap-directory.example");
    expect(screen.getByText(/Failed:/).parentElement?.textContent).toContain("1 left");
    expect(screen.getByText("29 of 30 drafts left this month · no credits used")).toBeTruthy();
    expect((screen.getByRole("button", { name: "Copy" }) as HTMLButtonElement).disabled).toBe(true);
    expect(screen.getByRole("button", { name: "Copy anyway" })).toBeTruthy();
    expect(screen.getByRole("link", { name: "Open source page" }).getAttribute("href")).toBe(
      row.example_url,
    );
    // Kyro never submits: only the owner's own marks.
    expect(screen.getByRole("button", { name: /Mark as submitted/ })).toBeTruthy();
    expect(screen.queryByRole("button", { name: /^(Submit|Post|Send)\b/ })).toBeNull();
    actions.editDraft.mockResolvedValue({ draft: { ...draft, body: "Edited", ready: true } });
    fireEvent.change(box, { target: { value: "Edited" } });
    await waitFor(() => expect(actions.editDraft).toHaveBeenCalledWith("b", "d1", "Edited"));
  });

  it("shows the upgrade path when the cap is reached", async () => {
    actions.createDraft.mockResolvedValue({
      error: "Your plan includes 30 Off-Site drafts a month.",
      upgrade: true,
    });
    render(<OffsiteView {...base} open="icap-directory.example" />);
    expect(await screen.findByText(/Your plan includes 30 Off-Site drafts a month/)).toBeTruthy();
    expect(screen.getByRole("link", { name: "See plans" })).toBeTruthy();
  });
});

describe("Reddit panel", () => {
  const thread: RedditPanel["threads"][number] = {
    key: "/r/lahore/comments/abc/best_accountant",
    url: "https://www.reddit.com/r/lahore/comments/abc/best_accountant/",
    title: "Best accountant in Lahore?",
    subreddit: "r/lahore",
    score: 4,
    points: [true, true, true, true, false],
    evidence: "cited in 7 of 50 answers across 2 engines",
    engines: ["chatgpt", "perplexity"],
    times_cited: 7,
    brand_mentioned: false,
    questions: ["best chartered accountant in Lahore"],
    status: "open",
    task_id: null,
    comment_url: null,
  };

  it("shows threads only from citations, with the score rule and no Reddit numbers", () => {
    const reddit = {
      ...noReddit,
      subreddits: [{ name: "r/lahore", citations: 7, threads: 1 }],
      threads: [thread],
    };
    render(<OffsiteView {...base} reddit={reddit} />);
    expect(screen.getByRole("link", { name: "Best accountant in Lahore?" })).toBeTruthy();
    expect(screen.getByRole("cell", { name: "7 of 50" })).toBeTruthy();
    expect(screen.getAllByRole("cell", { name: "ChatGPT, Perplexity" })).toHaveLength(2);
    expect(screen.getByRole("button", { name: /^r\/lahore/ })).toBeTruthy();
    expect(screen.getByText(/Votes, comments and thread age are not/)).toBeTruthy();
    expect(screen.queryByText(/upvote/i)).toBeNull();
  });

  it("says when nothing is cited, without a made-up number", () => {
    render(<OffsiteView {...base} />);
    expect(screen.getByText(/No Reddit threads cited for your prompts yet/)).toBeTruthy();
  });

  it("drafts a reply when the workspace opens, with the note and the checks, and never a post button", async () => {
    const reddit = { ...noReddit, threads: [thread] };
    actions.createDraft.mockResolvedValue({
      draft: {
        ...draft,
        id: "r1",
        kind: "reddit_reply",
        target: thread.key,
        body: "Disclosure: I work with Zafar & Co. in Lahore.",
        note: "Based on the thread title and your question: read the thread before you post.",
        ready: true,
        checks: [{ id: "link", label: "No link included", passed: true, detail: null }],
      },
    });
    const { unmount } = render(<OffsiteView {...base} reddit={reddit} />);
    // Nothing is drafted or counted before the owner opens a workspace.
    expect(actions.createDraft).not.toHaveBeenCalled();
    unmount();
    render(<OffsiteView {...base} reddit={reddit} thread={thread.key} />);
    await waitFor(() =>
      expect(actions.createDraft).toHaveBeenCalledWith("b", "thread", thread.key, "en", ""),
    );
    expect(await screen.findByText(/read the thread before you post/)).toBeTruthy();
    expect(screen.getByText("No link included")).toBeTruthy();
    expect(screen.queryByRole("button", { name: /^post|submit|send/i })).toBeNull();
  });

  it("locks drafting on Free", () => {
    const reddit = { ...noReddit, threads: [thread] };
    render(
      <OffsiteView {...base} reddit={reddit} draftLock={{ id: "starter", name: "Starter" }} />,
    );
    const links = screen.queryAllByRole("link").map((a) => a.getAttribute("href") ?? "");
    expect(links.some((href) => href.includes("thread="))).toBe(false);
    expect(screen.getByRole("link", { name: /^Draft reply\. / })).toBeTruthy();
  });
});

describe("Reviews", () => {
  const platform: Reviews["rows"][number] = {
    platform: "google-business-profile",
    name: "Google Business Profile",
    example_url: "https://g.page/r/x",
    why: "cited in 5 of 50 answers",
    cited_in: 5,
    with_brand: 0,
    engines: ["chatgpt"],
    status: "open",
    task_id: null,
    current: true,
  };

  it("lists cited platforms with the owner's status and drafts on click, with no send", async () => {
    actions.createDraft.mockResolvedValue({
      draft: {
        ...draft,
        id: "q1",
        kind: "review_request",
        target: platform.platform,
        language: "ur",
        body: "[ADD REVIEW LINK]",
        ready: false,
      },
    });
    render(
      <OffsiteView
        {...base}
        reviews={{ ...noReviews, rows: [platform] }}
        review={platform.platform}
      />,
    );
    expect(screen.getByText("Cited in 5 of 50 answers")).toBeTruthy();
    expect(screen.getByText("Not started")).toBeTruthy();
    await screen.findByText(/Kyro never sends this/);
    expect(actions.createDraft).toHaveBeenCalledWith("b", "review", platform.platform, "en");
    const urdu = screen.getByRole("button", { name: "Urdu" }) as HTMLButtonElement;
    await waitFor(() => expect(urdu.disabled).toBe(false));
    fireEvent.click(urdu);
    await waitFor(() =>
      expect(actions.createDraft).toHaveBeenCalledWith("b", "review", platform.platform, "ur"),
    );
    expect(await screen.findByText(/Kyro never sends this/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: /^send/i })).toBeNull();
  });

  it("says when no review page is cited", () => {
    render(<OffsiteView {...base} />);
    expect(screen.getByText("No review page is cited in the latest 50 answers.")).toBeTruthy();
  });
});

describe("Progress", () => {
  it("shows no zero when the answers are too old for the plan", () => {
    render(<OffsiteView {...base} brand={{ ...brand, results_hidden: true }} />);
    const strip = screen.getByRole("region", { name: "Off-Site summary" });
    expect(strip.textContent).toContain("–citation gaps open");
    expect(strip.textContent).toContain("–Reddit threads cited by AI");
  });

  it("shows the summary strip from the API and waits for the second week", () => {
    render(<OffsiteView {...base} />);
    expect(screen.getByText("25%")).toBeTruthy();
    expect(screen.getByText("actions done or verified")).toBeTruthy();
    expect(screen.getByText("Changes appear after the second week of AI answers.")).toBeTruthy();
    expect(
      screen.getByRole("button", { name: /Refresh: re-read stored data, no cost/ }),
    ).toBeTruthy();
  });

  it("lists new and lost sources", () => {
    const changes: OffsiteChanges = {
      ...oneWeek,
      previous_week: "2026-12-07",
      new: [{ key: "dawn.com", kind: "media", url: "https://www.dawn.com/x", title: null }],
      lost: [
        {
          key: "/r/lahore/comments/b2/audit_fees",
          kind: "reddit",
          url: "https://example.org/thread",
          title: "Audit fees",
        },
      ],
    };
    render(<OffsiteView {...base} changes={changes} />);
    expect(screen.getByRole("link", { name: "dawn.com" })).toBeTruthy();
    expect(screen.getByRole("link", { name: "Audit fees" })).toBeTruthy();
  });
});
