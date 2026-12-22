import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { ChangesSummary, ResultsView, scaleOf } from "@/app/results/view";
import type { ChangeResults, TrackedChange } from "@/lib/api";
import { points, reasonText, shownBand } from "@/lib/results";

afterEach(cleanup);

// Fixture 1 of docs/results_hand_calculation.md: Helped, net 0.82639, band 0.44214 to 1.21064.
const helped: TrackedChange = {
  change_set_id: "c1",
  title: "Tax filing services",
  url: "https://a.example/tax",
  exported_at: "2026-11-16T09:00:00Z",
  detected_live_at: "2026-11-18T09:00:00Z",
  weeks_since_live: 4,
  verdict: "helped",
  reason: null,
  evidence: "held_out",
  held_out_pages: ["Audit services"],
  week: "2026-12-07",
  snapshots: 3,
  tests: 1,
  level: 0.95,
  changed: { questions: 3, before_named: 1, before_total: 12, after_named: 8, after_total: 9 },
  held: { questions: 4, before_named: 3, before_total: 16, after_named: 2, after_total: 12 },
  net: 0.82639,
  low: 0.44214,
  high: 1.21064,
  model_changed: false,
  computed_at: "2026-12-14T01:00:00Z",
};
const early: TrackedChange = {
  ...helped,
  change_set_id: "c2",
  title: "Contact",
  verdict: "too_early",
  reason: "few_snapshots",
  snapshots: 2,
  changed: { questions: 2, before_named: 0, before_total: 8, after_named: 1, after_total: 4 },
  held: { questions: 2, before_named: 1, before_total: 8, after_named: 1, after_total: 4 },
  net: null,
  low: null,
  high: null,
};
const results = (changes: TrackedChange[]): ChangeResults => ({
  changes,
  counts: Object.fromEntries(changes.map((c) => [c.verdict, 1])),
  test_weeks: 8,
  method: "w01-2026-12-1",
});

describe("Results", () => {
  it("shows the stored counts, band and plain-language method", () => {
    render(<ResultsView results={results([helped, early])} />);
    expect(screen.getByText("1 of 12 → 8 of 9")).toBeTruthy();
    expect(screen.getByText("3 of 16 → 2 of 12")).toBeTruthy();
    expect(screen.getByText("+83 pts")).toBeTruthy();
    expect(screen.getByText(/95% band \+44 to \+121/)).toBeTruthy();
    expect(screen.getByText("2 of 3 weekly snapshots after the change so far.")).toBeTruthy();
    expect(screen.getByText(/It is not proof of cause/)).toBeTruthy();
    expect(screen.getByText(/is a normal result/)).toBeTruthy();
    expect(
      screen.getByRole("img", { name: /net change \+83 points, band \+44 to \+121, Helped/ }),
    ).toBeTruthy();
  });

  it("never draws a number for a change that is too early", () => {
    render(<ResultsView results={results([early])} />);
    expect(screen.queryByText(/pts/)).toBeNull();
    expect(screen.getByText("Waiting for enough weekly snapshots")).toBeTruthy();
  });

  it("labels before-and-after rows as weaker evidence", () => {
    const row = {
      ...helped,
      evidence: "before_after" as const,
      held_out_pages: [],
      held: null,
      verdict: "higher_after" as const,
    };
    render(<ResultsView results={results([row])} />);
    expect(screen.getByText("Before and after only: weaker evidence")).toBeTruthy();
    expect(screen.getAllByText("Higher after you published").length).toBeGreaterThan(0);
    expect(screen.queryByText("Helped", { selector: ".tag" })).toBeNull();
  });

  it("has an empty and an error state", () => {
    render(<ResultsView results={results([])} />);
    expect(screen.getByText("No changes to measure yet")).toBeTruthy();
    cleanup();
    render(<ResultsView results="error" />);
    expect(screen.getByText(/could not load your results/)).toBeTruthy();
  });

  it("the dashboard card links to Results and hides on plans without it", () => {
    const { container } = render(<ChangesSummary results={null} />);
    expect(container.innerHTML).toBe("");
    render(<ChangesSummary results={results([helped])} />);
    expect(screen.getByRole("link", { name: "Open Results" }).getAttribute("href")).toBe(
      "/results",
    );
    expect(screen.getByText("Helped")).toBeTruthy();
  });

  it("formats points and clamps the band to what is possible", () => {
    expect(points(0.82639)).toBe("+83");
    expect(points(-0.05)).toBe("−5");
    expect(points(0)).toBe("0");
    expect(shownBand(-0.4, 1.4, false)).toEqual([-0.4, 1]);
    expect(shownBand(-2.5, 2.5, true)).toEqual([-2, 2]);
    expect(reasonText("ended_early", 1)).toMatch(/ended without a verdict/);
    expect(reasonText(null, 3)).toBeNull();
    expect(scaleOf([helped])).toBe(150); // Band up to +121 points: the axis reaches ±150.
    expect(scaleOf([early])).toBe(100);
  });
});
