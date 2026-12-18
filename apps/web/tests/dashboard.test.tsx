import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { DashboardView } from "@/app/dashboard/view";
import type { Brand, EngineScore } from "@/lib/api";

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

const show = (value: EngineScore | null | "error") =>
  render(<DashboardView brand={brand} score={value} results={[]} readiness={null} />);

afterEach(cleanup);

describe("dashboard", () => {
  it("shows no number before anything is measured", () => {
    const { container } = show(null);
    expect(screen.getByText("Not measured yet")).toBeDefined();
    expect(container.textContent).not.toMatch(/\/ 100/);
    expect(container.textContent).not.toContain("data as of");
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
    expect(screen.getByText("Not measured yet")).toBeDefined();
  });

  it("shows a true zero as zero, with its band", () => {
    show(
      score({ measured: 0, low: 0, high: 28, answers: 10, computed_at: "2026-12-17T10:00:00Z" }),
    );
    expect(screen.getByText("0")).toBeDefined();
    expect(screen.getByText(/95% band 0–28/)).toBeDefined();
    expect(screen.getByText(/data as of 17 Dec 2026, 10:00/)).toBeDefined();
  });

  it("names the engine the answers came from", () => {
    render(
      <DashboardView
        brand={brand}
        score={score({ engine: "gemini", engine_name: "Gemini" })}
        results={[]}
        readiness={null}
        engine={{ name: "Gemini", provider: "Google" }}
      />,
    );
    expect(screen.getByText("Measured Score on Gemini")).toBeDefined();
    expect(screen.getByText(/come from Google’s official API/)).toBeDefined();
    expect(screen.queryByText(/ChatGPT/)).toBeNull();
  });

  it("says how often the plan asks", () => {
    const { rerender } = render(
      <DashboardView brand={brand} score={null} results={[]} readiness={null} weekly={true} />,
    );
    expect(screen.getByText(/asked once a week on every engine of your plan/)).toBeDefined();
    expect(screen.queryByText(/Free plan/)).toBeNull();
    rerender(
      <DashboardView brand={brand} score={null} results={[]} readiness={null} weekly={false} />,
    );
    expect(screen.getByText(/Free plan: your questions are asked once/)).toBeDefined();
  });

  it("names a change only beyond noise, and a model change", () => {
    const base = { measured: 40, low: 30, high: 52, answers: 10, model_id: "m-2" };
    const previous = { week: "2026-12-07", measured: 10, low: 3, high: 25 };
    const { rerender } = show(score({ ...base, previous, change: "up", previous_model_id: "m-1" }));
    expect(screen.getByText(/Up beyond noise since the week of 7 Dec 2026/)).toBeDefined();
    expect(screen.getByText(/model changed from m-1 to m-2/)).toBeDefined();
    rerender(
      <DashboardView
        brand={brand}
        score={score({ ...base, previous, change: "within_noise", previous_model_id: "m-2" })}
        results={[]}
        readiness={null}
      />,
    );
    expect(screen.getByText(/Within noise: the bands overlap/)).toBeDefined();
    expect(screen.queryByText(/model changed/)).toBeNull();
  });

  it("says which part could not be loaded", () => {
    render(<DashboardView brand={brand} score="error" results="error" readiness="error" />);
    expect(screen.getAllByRole("alert")).toHaveLength(4);
  });
});
