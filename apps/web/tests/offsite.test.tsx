import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { OffsiteView } from "@/app/offsite/view";
import type { Brand, CitationGaps } from "@/lib/api";

vi.mock("@/app/offsite/actions", () => ({ setGapStatus: vi.fn() }));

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

afterEach(cleanup);

describe("Off-Site citation gaps", () => {
  it("shows the stored row, its source and the banner date", () => {
    render(<OffsiteView brand={brand} gaps={gaps} />);
    expect(screen.getByText(/data as of 15 Dec 2026/)).toBeTruthy();
    expect(screen.getByText("ICAP firm directory")).toBeTruthy();
    expect(screen.getByText("6 of 50 answers")).toBeTruthy();
    expect(screen.getByText("ChatGPT, Perplexity")).toBeTruthy();
    expect(screen.getByRole("button", { name: /Mark as submitted/ })).toBeTruthy();
    // Kyro never submits for the owner: there is no submit or post action.
    expect(screen.queryByRole("button", { name: /^(Submit|Post|Send)/ })).toBeNull();
  });

  it("says not measured yet before any answer, never a zero", () => {
    render(
      <OffsiteView brand={brand} gaps={{ ...gaps, week: null, rows: [], data_as_of: null }} />,
    );
    expect(screen.getByText(/not measured yet/)).toBeTruthy();
    expect(screen.getByText(/appear after the first AI answers/)).toBeTruthy();
  });

  it("locks the rest on Free", () => {
    render(
      <OffsiteView
        brand={brand}
        gaps={{ ...gaps, shown_limit: 3, more_locked: 2, required_plan: "starter" }}
      />,
    );
    expect(screen.getByText(/2 more citation gaps and drafting start on a paid plan/)).toBeTruthy();
  });

  it("shows an error, not an empty table, when loading fails", () => {
    render(<OffsiteView brand={brand} gaps="error" />);
    expect(screen.getByText(/could not load this section/)).toBeTruthy();
  });
});
