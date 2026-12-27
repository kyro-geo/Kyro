import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { DashboardView } from "@/app/dashboard/view";
import type { Brand, EngineScore, ShareOfVoice, Visibility } from "@/lib/api";

vi.mock("@/app/setup/actions", () => ({ askAgain: vi.fn() }));

const brand = { id: "b", name: "Example Dental", domain: "a.example", crawl: null } as Brand;
const waiting = { questions: 10, waiting: 0, lost: 0, failed: 0, unread: 0, answered: 10 };
const score = (changes: Partial<EngineScore>, progress = {}): EngineScore => ({
  engine: "chatgpt",
  engine_name: "ChatGPT",
  week: "2026-12-14",
  measured: null,
  low: null,
  high: null,
  answers: 0,
  mentions: 0,
  model_id: null,
  previous_model_id: null,
  previous: null,
  change: null,
  computed_at: null,
  progress: { ...waiting, failure_codes: [], ...progress },
  ...changes,
});

const nothing: Visibility = {
  index: null,
  measured: null,
  readiness: null,
  google: null,
  weights: { measured: 0.5, readiness: 0.35, google: 0.15 },
  missing: ["readiness", "google"],
  engines: [],
  left_out: [],
  previous: null,
  change: null,
  computed_at: null,
};
const index = { week: "2026-12-14", value: 58.24, low: 46.47, high: 70 };
const measured: Visibility = {
  ...nothing,
  index,
  measured: 50,
  readiness: 70,
  missing: ["google"],
  engines: ["ChatGPT", "Gemini"],
  computed_at: "2026-12-17T10:00:00Z",
};

type Props = Parameters<typeof DashboardView>[0];
const view = (props: Partial<Props> = {}) => (
  <DashboardView
    brand={brand}
    scores={[]}
    visibility={nothing}
    results={[]}
    readiness={null}
    {...props}
  />
);
const show = (value: EngineScore) => render(view({ scores: [value] }));

afterEach(cleanup);

describe("dashboard", () => {
  it("shows no number before anything is measured", () => {
    const { container } = render(view());
    expect(screen.getByText(/The index starts with the first measured answers/)).toBeDefined();
    expect(container.textContent).not.toMatch(/\/ 100/);
    expect(container.textContent).not.toContain("data as of");
  });

  it("never says that nothing was asked when the answers are too old for the plan", () => {
    const { container } = render(view({ brand: { ...brand, results_hidden: true } }));
    expect(screen.getByText("Hidden on your plan")).toBeDefined();
    expect(container.textContent).not.toMatch(/not been asked|No question has|first measured/);
  });

  it("shows progress while the questions are asked", () => {
    show(score({}, { waiting: 7, answered: 3 }));
    expect(screen.getByRole("status").textContent).toContain("3 of 10 questions finished");
    expect(screen.queryByRole("button")).toBeNull();
  });

  it("offers to ask again when questions were lost", () => {
    show(score({}, { waiting: 7, lost: 7, answered: 3 }));
    expect(screen.getByText(/7 of 10 questions have no result/)).toBeDefined();
    expect(screen.getByRole("button", { name: "Ask the missing questions again" })).toBeDefined();
  });

  it("gives no score when an answer could not be read", () => {
    show(score({}, { unread: 1, failure_codes: ["reading_invalid"] }));
    expect(
      screen.getByText(/1 of 10 answers could not be read, so there is no score/),
    ).toBeDefined();
    expect(screen.getAllByText("Not measured yet")).toBeDefined();
  });

  it("shows a true zero as zero, with its band and its number of answers", () => {
    show(score({ measured: 0, low: 0, high: 28, answers: 10 }));
    expect(screen.getByText("0")).toBeDefined();
    expect(screen.getByText("95% band 0–28 · 10 probes")).toBeDefined();
  });

  it("shows every engine, also the ones without a score", () => {
    render(
      view({
        scores: [
          score({ measured: 44, low: 30, high: 58, answers: 9, mentions: 4 }),
          score({ engine: "gemini", engine_name: "Gemini" }, { failed: 10 }),
        ],
        weekly: true,
      }),
    );
    expect(screen.getByText("ChatGPT")).toBeDefined();
    expect(screen.getByText("44")).toBeDefined();
    expect(screen.getByText("Gemini")).toBeDefined();
    expect(screen.getAllByText("Not measured yet")).toBeDefined();
    expect(screen.getByText(/10 of 10 questions have no result/)).toBeDefined();
    expect(screen.queryByText(/Free plan/)).toBeNull();
  });

  it("shows readiness as an estimate, not as the index, before any answer", () => {
    render(view({ visibility: { ...nothing, readiness: 71, missing: ["google"] }, weekly: false }));
    expect(screen.getByText("Readiness (estimate) 71 / 100")).toBeDefined();
    expect(screen.queryByText(/95% band/)).toBeNull();
    expect(screen.getByText(/Free plan: your questions are asked once/)).toBeDefined();
  });

  it("shows how the index is made and names the part that is missing", () => {
    const { container } = render(view({ visibility: measured }));
    expect(container.textContent).toContain("95% band 46–70, the coloured part of the scale");
    expect(container.textContent).toContain(
      "0.50 × Measured (50) + 0.35 × Readiness (70) + 0.15 × Google presence (not measured)",
    );
    expect(screen.getByText("Google presence unavailable.")).toBeDefined();
    expect(screen.getByText(/They have not been tested against results/)).toBeDefined();
    expect(container.textContent).not.toMatch(/vs last week/);
    expect(container.textContent).toContain("data as of 17 Dec 2026");
  });

  it("calls the index up or down only beyond noise, and names an engine it leaves out", () => {
    const previous = { week: "2026-12-07", value: 55, low: 44, high: 66 };
    const { container, rerender } = render(
      view({ visibility: { ...measured, previous, change: "within_noise", left_out: ["Claude"] } }),
    );
    expect(screen.getByText("▲ +3 vs last week · within noise")).toBeDefined();
    expect(container.textContent).toContain("not yet a confirmed change");
    expect(container.textContent).toContain(
      "Not in it, because this week has no score yet: Claude",
    );
    rerender(
      view({ visibility: { ...measured, previous: { ...previous, value: 20 }, change: "up" } }),
    );
    expect(screen.getByText("▲ +38 vs last week")).toBeDefined();
  });

  it("compares the share of voice, and says when the order is not certain", () => {
    const point = { week: "2026-12-14", k: 5, n: 20, share: 0.25, low: 0.11, high: 0.47 };
    const you = {
      competitor_id: null,
      name: "Example Dental",
      is_own: true,
      series: [point],
      current: point,
      change_points: null,
      change: null,
      rank: 2,
      rank_within_noise: true,
    };
    const other = {
      ...you,
      competitor_id: "c",
      name: "Other Clinic",
      is_own: false,
      current: { ...point, k: 6, share: 0.3 },
      rank: 1,
    };
    const sov = {
      weeks: ["2026-12-14"],
      businesses: [other, you],
    } as unknown as ShareOfVoice;
    render(view({ sov }));
    expect(screen.getByText("30%")).toBeDefined();
    expect(screen.getByText("20 answers · 95% bands")).toBeDefined();
    expect(screen.getByText(/Your band overlaps Other Clinic/)).toBeDefined();
  });

  it("links to the claims that the website contradicts, only when there are some", () => {
    const { rerender } = render(view({ contradicted: 2 }));
    expect(screen.getByText(/2 claims AI makes about you are contradicted/)).toBeDefined();
    rerender(view());
    expect(screen.queryByText(/contradicted/)).toBeNull();
  });

  it("names a change only beyond noise, and a model change", () => {
    const base = { measured: 40, low: 30, high: 52, answers: 10, model_id: "m-2" };
    const previous = { week: "2026-12-07", measured: 10, low: 3, high: 25 };
    const { rerender } = show(score({ ...base, previous, change: "up", previous_model_id: "m-1" }));
    expect(screen.getByText(/Up beyond noise since the week of 7 Dec 2026/)).toBeDefined();
    expect(screen.getByText(/model changed from m-1 to m-2/)).toBeDefined();
    rerender(
      view({
        scores: [score({ ...base, previous, change: "within_noise", previous_model_id: "m-2" })],
      }),
    );
    expect(screen.queryByText(/beyond noise/)).toBeNull();
    expect(screen.queryByText(/model changed/)).toBeNull();
  });

  it("says which part could not be loaded", () => {
    render(
      view({
        scores: "error",
        visibility: "error",
        sov: "error",
        results: "error",
        readiness: "error",
      }),
    );
    expect(screen.getAllByRole("alert")).toHaveLength(5);
  });

  it("keeps the explanation behind a closed i, and the score itself in view", () => {
    render(view({ visibility: measured }));
    const about = screen.getByLabelText("About Combined Visibility Index");
    const info = about.closest("details")!;
    expect(info.open).toBe(false);
    expect(info.textContent).toContain("Google presence unavailable.");
    fireEvent.click(about);
    expect(info.open).toBe(true);
    expect(screen.getByText("58").closest("details")).toBeNull();
  });
});
