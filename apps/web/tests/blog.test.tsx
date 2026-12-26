import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { save, startOwn } from "@/app/blog-writer/actions";
import { Preview } from "@/app/blog-writer/forms";
import { BlogView } from "@/app/blog-writer/view";
import type { ArticleDraft, ArticleObservation, BlogBrief, BlogTopics, Brand } from "@/lib/api";
import { apply, blocks, placeholders, seoChecks, words } from "@/lib/blog";
import { safeLink, toMarkdown, toNodes } from "@/lib/rich";

vi.mock("@/app/blog-writer/actions", () => ({
  generate: vi.fn(),
  startOwn: vi.fn(),
  save: vi.fn(),
  restore: vi.fn(),
  discard: vi.fn(),
  suggestMetadata: vi.fn(),
  copyArticle: vi.fn(),
  pullRequest: vi.fn(),
  liveUrl: vi.fn(),
  confirmPublished: vi.fn(),
}));
vi.mock("@/app/settings/actions", () => ({ startGitHub: vi.fn() }));
vi.mock("@/app/improve/actions", () => ({ saveFact: vi.fn(), deleteFact: vi.fn() }));
afterEach(cleanup);

const B = "00000000-0000-0000-0000-00000000000b";
const T = "00000000-0000-0000-0000-00000000000a";
const D = "00000000-0000-0000-0000-00000000000d";
const brand = {
  id: B,
  name: "Example Dental",
  domain: "a.example",
  crawl: null,
} as unknown as Brand;
const topics: BlogTopics = {
  data_as_of: "2026-12-20T10:00:00Z",
  topics: [
    {
      task_id: T,
      topic: "Dentist fees in Lahore",
      source: "topic",
      competitors: ["Rival Dental"],
      priority: "high",
      status: "open",
      why: ["Rival Dental is named for 3 of your questions."],
      draft_id: null,
      created_at: "2026-12-18T10:00:00Z",
    },
  ],
};
const brief: BlogBrief = {
  task_id: T,
  topic: "Dentist fees in Lahore",
  source: "topic",
  why: ["Rival Dental is named for 3 of your questions."],
  competitors: ["Rival Dental"],
  existing_page: null,
  prompts: [{ id: "p1", text: "dentist fees lahore", lost: true, selected: true }],
  city: "Lahore",
  languages: ["en", "ur-Latn", "ur"],
  formats: ["how_to", "guide"],
  costs: { article: 3, article_refresh: 3, suggest_metadata: 1 },
  facts: 2,
  draft_id: null,
};
const draft = {
  id: D,
  task_id: T,
  job_id: null,
  mode: "generated",
  language: "en",
  topic: "Dentist fees in Lahore",
  format: "how_to",
  city: null,
  prompt_ids: ["p1"],
  title: "Dentist fees",
  body: "Check-ups cost [ADD VERIFIED STAT].",
  seo: {},
  version: 2,
  passages: [],
  evidence_changed: false,
  export_kind: null,
  exported_at: null,
  live_url: null,
  detected_at: null,
  confirmed_at: null,
  created_at: "2026-12-20T10:00:00Z",
  updated_at: "2026-12-20T10:00:00Z",
  versions: [
    { version: 1, label: "Generated", created_at: "2026-12-20T10:00:00Z" },
    { version: 2, label: "Edited", created_at: "2026-12-20T11:00:00Z" },
  ],
} as unknown as ArticleDraft;
const rate = { weeks: 0, answers: 0, mentioned: 0, rate: null, low: null, high: null };
const observed: ArticleObservation = {
  draft_id: D,
  detected_at: null,
  questions: ["dentist fees lahore"],
  state: "not_live",
  weeks_after: 0,
  before: rate,
  after: rate,
  weekly: [],
  note: "Not found on your site yet.",
};
const base = {
  brand,
  topics,
  topicId: null,
  brief: null,
  job: null,
  draft: null,
  checks: null,
  observed: null,
  github: null,
  lock: null,
  exportLock: null,
  pullLock: null,
  notice: null,
};

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), replace: vi.fn(), refresh: vi.fn() }),
}));

describe("Blog Writer", () => {
  it("shows Free the topics but no way to write", () => {
    render(<BlogView {...base} lock={{ id: "starter", name: "Starter" }} />);
    expect(screen.getByText("Dentist fees in Lahore")).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Generate Blog/ })).toBeNull();
    expect(screen.getByRole("link", { name: /See Starter/ })).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Write my own/ })).toBeNull();
  });

  it("shows an empty state that leads to topic gaps", () => {
    render(<BlogView {...base} topics={{ topics: [], data_as_of: null }} />);
    expect(screen.getByRole("link", { name: "topic gaps" })).toBeTruthy();
  });

  it("offers the brief with the credit cost read from the API", () => {
    render(
      <BlogView
        {...base}
        topicId={T}
        brief={brief}
        credits={{ left: 20, article: 3, metadata: 1 }}
      />,
    );
    expect(screen.getByRole("button", { name: "Generate Blog" })).toBeTruthy();
    expect(screen.getByText(/20 credits left this month · article 3 · metadata 1/)).toBeTruthy();
    expect(screen.getByRole("radio", { name: "Write my own" })).toBeTruthy();
    expect(screen.getByRole("checkbox", { name: /dentist fees lahore/ })).toBeTruthy();
  });

  it("locks the pull request below Pro and asks before discarding", () => {
    render(
      <BlogView
        {...base}
        draft={draft}
        observed={observed}
        pullLock={{ id: "pro", name: "Pro" }}
      />,
    );
    expect(screen.getByRole("link", { name: /Needs Pro/ })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Copy" })).toBeTruthy();
    const discard = screen.getByRole("button", { name: "Discard draft" }) as HTMLButtonElement;
    expect(discard.disabled).toBe(true);
    expect(screen.getByText(/deletes this draft and all its versions/)).toBeTruthy();
    // The topics stay in place, with the editor in the card below them.
    expect(screen.getByRole("heading", { name: /^Topics/ })).toBeTruthy();
    expect(screen.getByRole("textbox", { name: "Article text" }).textContent).toContain(
      "[ADD VERIFIED STAT]",
    );
    expect(screen.getAllByRole("button", { name: "Restore" })).toHaveLength(1);
    expect(screen.getByLabelText("Published at")).toBeTruthy();
    expect(screen.queryByText(/caused/i)).toBeNull();
  });

  it("opens a blank editor on Write my own and makes the draft at the first words", async () => {
    vi.mocked(startOwn).mockResolvedValue({ id: D, version: 1 });
    vi.mocked(save).mockResolvedValue({ done: "Saved.", version: 2 });
    render(<BlogView {...base} credits={{ left: 20, article: 3, metadata: 1 }} />);
    fireEvent.click(screen.getByRole("radio", { name: "Write my own" }));
    const area = screen.getByRole("textbox", { name: "Article text" });
    expect(screen.queryByRole("button", { name: "Generate Blog" })).toBeNull();
    expect(startOwn).not.toHaveBeenCalled();
    fireEvent.change(screen.getByLabelText("Article title"), { target: { value: "My guide" } });
    area.replaceChildren(...toNodes("Our own words."));
    fireEvent.input(area);
    await waitFor(() => expect(save).toHaveBeenCalled(), { timeout: 4000 });
    expect(startOwn).toHaveBeenCalledWith(B, "My guide", "en");
    expect(vi.mocked(save).mock.calls[0]![2]).toMatchObject({
      title: "My guide",
      body: "Our own words.",
      base_version: 1,
    });
  });
});

describe("the editor's Markdown", () => {
  it("previews data, never HTML, and marks placeholders", () => {
    render(<Preview body={"## Fees\n\n<script>alert(1)</script> [ADD VERIFIED STAT]"} />);
    expect(document.querySelector("script")).toBeNull();
    expect(screen.getByText("[ADD VERIFIED STAT]").tagName).toBe("MARK");
    expect(screen.getByRole("heading", { name: "Fees" })).toBeTruthy();
  });

  it("keeps the same Markdown through the formatted view", () => {
    const text =
      "# One\n\nA **bold** and *soft* [link](https://a.example/x) with `code`.\n\n- one\n- two\n\n1. first\n2. second\n\n> said\n\n```\nline 1\nline 2\n```\n\n![Office](https://a.example/o.png)";
    const root = document.createElement("div");
    root.append(...toNodes(text));
    expect(toMarkdown(root)).toBe(text);
    expect(root.querySelectorAll("strong, em, code, a, img")).toHaveLength(5);
  });

  it("never turns text into HTML or an unsafe link", () => {
    const root = document.createElement("div");
    root.append(...toNodes("<img src=x onerror=alert(1)> [go](javascript:alert(1))"));
    expect(root.querySelector("img, a, script")).toBeNull();
    expect(safeLink("javascript:alert(1)")).toBeNull();
    expect(safeLink("//evil.example")).toBeNull();
    expect(safeLink("/services")).toBe("/services");
  });

  it("checks the focus keyword and the lengths", () => {
    const passed = seoChecks(
      { meta_title: "Dentist fees", focus_keyword: "dentist fees", slug: "dentist-fees" },
      "## Start\n\nDentist fees depend on scope.",
    ).map((check) => check.passed);
    expect(passed).toEqual([true, true, false, true, true, false]);
  });

  it("reads lists, quotes and code", () => {
    const found = blocks("- one\n- two\n\n1. first\n\n> said\n\n```\ncode\n```");
    expect(found.map((b) => b.kind)).toEqual(["list", "list", "quote", "code"]);
  });

  it("counts words in Urdu too, and placeholders", () => {
    expect(words("فیس کتنی ہے؟ **Rs**")).toBe(4);
    expect(placeholders("[ADD VERIFIED STAT] and [ADD QUOTE]")).toBe(2);
  });

  it("wraps the selection and starts lines", () => {
    expect(apply("fees", 0, 4, "bold").value).toBe("**fees**");
    expect(apply("a\nfees", 2, 2, "h2").value).toBe("a\n## fees");
  });
});
