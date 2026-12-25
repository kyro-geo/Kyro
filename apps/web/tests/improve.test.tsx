import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { buildJsonLd, markCopied, saveFact } from "@/app/improve/actions";
import { ImproveView } from "@/app/improve/view";
import type { Brand, ChangeMeasure, Diagnostics, OptEdit, OptJob, OptTask } from "@/lib/api";
import { decidable, rate } from "@/lib/improve";

vi.mock("@/app/improve/actions", () => ({
  rewrite: vi.fn(),
  decide: vi.fn(),
  makeChangeSet: vi.fn(),
  markCopied: vi.fn(async () => ({ done: "Noted." })),
  saveFact: vi.fn(async () => ({})),
  deleteFact: vi.fn(async () => ({})),
  buildJsonLd: vi.fn(async () => ({})),
  confirmApplied: vi.fn(),
  pullRequest: vi.fn(),
}));
afterEach(cleanup);

const B = "00000000-0000-0000-0000-00000000000b";
const T = "00000000-0000-0000-0000-00000000000a";
const brand = {
  id: B,
  name: "Example Dental",
  domain: "a.example",
  crawl: null,
} as unknown as Brand;
const diagnostics: Diagnostics = { state: "diagnosed", pages: [], pages_read: 0, data_as_of: null };
const task = {
  id: T,
  module: "improve_pages",
  kind: "rewrite",
  source: "prompt",
  title: "Fees page",
  target_url: "https://a.example/fees",
  page_id: null,
  prompt_id: null,
  passage_id: "00000000-0000-0000-0000-0000000000c1",
  priority: "high",
  status: "in_progress",
  why: ["A rival was named for “dentist fees in Lahore”."],
  created_at: "2026-12-18T10:00:00Z",
  job_id: null,
  change_set_id: null,
} as OptTask;
const edit = (over: Partial<OptEdit>): OptEdit =>
  ({
    id: "e1",
    passage_id: null,
    original: "Our fees are fair.",
    proposed: "Check-ups cost from Rs 2,000.",
    evidence_refs: [],
    verdict: "accepted",
    reason: null,
    why: null,
    key_points: {},
    decision: null,
    final_text: null,
    decided_at: null,
    created_at: "2026-12-18T10:00:00Z",
    stale: false,
    ...over,
  }) as OptEdit;
const base = {
  brand,
  diagnostics,
  tasks: [task],
  task,
  job: null,
  change: null,
  measure: null,
  github: null,
  fixLock: null,
  exportLock: null,
};

describe("Improve Pages", () => {
  it("shows Free accounts the task but locks the rewrite", () => {
    render(<ImproveView {...base} fixLock={{ id: "starter", name: "Starter" }} />);
    expect(screen.getByText(/Why this task/)).toBeTruthy();
    expect(screen.getByRole("link", { name: /Needs Starter/ })).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Rewrite/ })).toBeNull();
  });

  it("offers a rewrite with its credit cost on a paid plan", () => {
    render(<ImproveView {...base} />);
    expect(screen.getByRole("button", { name: "Rewrite this section · 2 credits" })).toBeTruthy();
  });

  it("labels verdicts and never lets a rejected or stale edit be accepted", () => {
    const job = {
      id: "j",
      task_id: T,
      status: "succeeded",
      error_code: null,
      credit_state: "charged",
      credits: 2,
      created_at: "2026-12-18T10:00:00Z",
      finished_at: "2026-12-18T10:01:00Z",
      edits: [
        edit({ id: "a" }),
        edit({ id: "r", verdict: "rejected" }),
        edit({ id: "s", stale: true }),
      ],
    } as OptJob;
    render(<ImproveView {...base} task={{ ...task, job_id: "j" }} job={job} />);
    const [ok, rejected, stale] = screen.getAllByRole("article", { name: "Proposed edit" }) as [
      HTMLElement,
      HTMLElement,
      HTMLElement,
    ];
    expect(within(ok).getByRole("button", { name: "Accept" })).toBeTruthy();
    expect(within(rejected).queryByRole("button", { name: "Accept" })).toBeNull();
    expect(within(stale).getByText(/Page changed/)).toBeTruthy();
    expect(within(stale).queryByRole("button", { name: "Accept" })).toBeNull();
    expect(decidable(edit({ decision: "accepted" }))).toBe(false);
  });

  it("measures without claiming a cause, with bands", () => {
    const r = { weeks: 2, answers: 8, mentioned: 8, rate: 1, low: 0.68, high: 1 };
    const measure: ChangeMeasure = {
      change_set_id: "c",
      detected_live_at: "2026-11-25T10:00:00Z",
      questions: ["q"],
      state: "higher_after",
      weeks_after: 2,
      before: { weeks: 4, answers: 16, mentioned: 4, rate: 0.25, low: 0.1, high: 0.5 },
      after: r,
      weekly: [],
      search_console: {
        connected: false,
        days_before: 0,
        days_after: 0,
        clicks_before: null,
        clicks_after: null,
        impressions_before: null,
        impressions_after: null,
        data_as_of: null,
      },
      note: "Observed after you published.",
      verdict: "unclear",
      verdict_week: "2026-12-14",
    };
    const change = {
      id: "c",
      export_kind: "copy",
      exported_at: "2026-11-24T10:00:00Z",
      created_at: "2026-11-24T10:00:00Z",
      title: null,
      url: null,
      blocks: [],
      html: "",
    } as never;
    render(
      <ImproveView
        {...base}
        task={{ ...task, change_set_id: "c" }}
        change={change}
        measure={measure}
      />,
    );
    fireEvent.click(screen.getByRole("tab", { name: "Measure" }));
    const tab = screen.getByRole("region", { name: "Measure" });
    expect(within(tab).getByText(/not proof of cause/)).toBeTruthy();
    expect(within(tab).getByText(/Connect Search Console/)).toBeTruthy();
    // FR-8.4: the held-out verdict from Results sits beside the before-and-after figures.
    expect(within(tab).getByText(/Results, week of 2026-12-14/)).toBeTruthy();
    expect(within(tab).getByText("Unclear")).toBeTruthy();
    expect(tab.textContent).not.toMatch(/caused|will increase|projected/i);
    expect(rate(r)).toBe("8 of 8 (100%, 95% band 68% to 100%)");
    expect(rate({ ...r, rate: null, low: null, high: null })).toBe("Not measured yet");
  });
  it("labels an FAQ with the lost question it answers, and shows heading suggestions", () => {
    const job = {
      id: "j",
      task_id: T,
      status: "succeeded",
      error_code: null,
      credit_state: "charged",
      credits: 2,
      created_at: "2026-12-18T10:00:00Z",
      finished_at: "2026-12-18T10:01:00Z",
      edits: [
        edit({
          id: "f",
          kind: "faq",
          original: "",
          question: "What does a check-up cost?",
          answers: "dentist fees in Lahore",
        }),
      ],
    } as OptJob;
    const structure = {
      page_id: "p",
      entity: "Example Dental is a dentist in Lahore.",
      outline: [{ level: 2 as const, text: "Do you open on Sunday?", reason: "A lost question." }],
      notes: [],
      current: [],
    };
    render(
      <ImproveView {...base} task={{ ...task, job_id: "j" }} job={job} structure={structure} />,
    );
    expect(screen.getByText(/answers the lost question “dentist fees in Lahore”/)).toBeTruthy();
    expect(screen.getAllByText("What does a check-up cost?")[0]).toBeTruthy();
    fireEvent.click(screen.getByRole("tab", { name: "Headings" }));
    const headings = screen.getByRole("region", { name: "Headings" });
    expect(within(headings).getByText("Example Dental is a dentist in Lahore.")).toBeTruthy();
    expect(within(headings).getByText("Do you open on Sunday?")).toBeTruthy();
  });

  it("previews the fixed section as text, never as HTML, and copies the escaped version", async () => {
    const writeText = vi.fn(async () => undefined);
    vi.stubGlobal("navigator", { ...navigator, clipboard: { writeText } });
    const hostile = '<img src=x onerror="alert(1)"> Ready in [ADD VERIFIED TIMELINE].';
    const change = {
      id: "c",
      export_kind: null,
      exported_at: null,
      created_at: "2026-11-24T10:00:00Z",
      title: "Fees",
      url: "https://a.example/fees",
      blocks: [{ before: "Our fees are fair.", after: hostile }],
      html: "<p>&lt;img&gt;</p>",
    } as never;
    render(<ImproveView {...base} change={change} />);
    const preview = screen.getByRole("region", { name: "Preview of the fixed section" });
    expect(preview.textContent).toContain(hostile);
    expect(preview.querySelector("img")).toBeNull();
    expect(preview.querySelector("mark")?.textContent).toBe("[ADD VERIFIED TIMELINE]");
    expect(screen.getByText(/starts with “Our fees are fair.”$/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Copy HTML" }));
    await waitFor(() => expect(markCopied).toHaveBeenCalled());
    expect(writeText).toHaveBeenCalledWith("<p>&lt;img&gt;</p>");
    vi.unstubAllGlobals();
  });

  const facts = [
    { id: "f1", source: "user", text: "Open on Sunday.", url: null, created_at: "" },
    { id: "f2", source: "crawled", text: "One office.", url: "https://a.example/contact" },
  ] as never;
  const page = { ...task, page_id: "00000000-0000-0000-0000-0000000000d1" } as OptTask;

  it("shows the evidence with its sources, and lets the owner add a fact", async () => {
    render(<ImproveView {...base} task={page} evidence={facts} creditsLeft={18} />);
    expect(screen.getByText("18 credits left")).toBeTruthy();
    fireEvent.click(screen.getByRole("tab", { name: "Evidence" }));
    expect(screen.getByText("Crawled page /contact")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Edit: One office." })).toBeNull();
    fireEvent.change(screen.getByLabelText("Add a fact"), { target: { value: "Free parking" } });
    fireEvent.click(screen.getByRole("button", { name: "Add fact" }));
    await waitFor(() => expect(saveFact).toHaveBeenCalled());
  });

  it("builds JSON-LD from accepted FAQs only", async () => {
    const faq = { kind: "faq", original: "", verdict: "accepted" } as const;
    const job = {
      id: "j",
      status: "succeeded",
      edits: [
        edit({ ...faq, id: "1", question: "Yes?", final_text: "Yes.", decision: "accepted" }),
        edit({ ...faq, id: "2", question: "Open?", decision: null }),
      ],
    } as unknown as OptJob;
    render(<ImproveView {...base} task={page} job={job} evidence={facts} />);
    fireEvent.click(screen.getByRole("tab", { name: "JSON-LD" }));
    fireEvent.click(screen.getByRole("button", { name: "Build JSON-LD" }));
    await waitFor(() => expect(buildJsonLd).toHaveBeenCalled());
    const form = vi.mocked(buildJsonLd).mock.calls[0]?.[1];
    expect(form?.getAll("question")).toEqual(["Yes?"]);
    expect(form?.get("type")).toBe("FAQPage");
  });

  it("lets Free read the evidence but not change it", () => {
    const lock = { plan: "Starter", price: null } as never;
    render(<ImproveView {...base} task={page} evidence={facts} fixLock={lock} />);
    fireEvent.click(screen.getByRole("tab", { name: "Evidence" }));
    expect(screen.getByText("Open on Sunday.")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Add fact" })).toBeNull();
    expect(screen.queryByRole("button", { name: /^Delete/ })).toBeNull();
  });
});
