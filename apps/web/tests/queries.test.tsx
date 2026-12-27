import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { testNewQuery } from "@/app/queries/actions";
import { QueriesView } from "@/app/queries/view";
import type { Brand, Question, Result } from "@/lib/api";
import { impact, rows, summary, wilson } from "@/lib/queries";

vi.mock("@/app/queries/actions", () => ({
  pinQuestion: vi.fn(),
  testNewQuery: vi.fn(async () => ({})),
  spotCheck: vi.fn(),
}));
afterEach(cleanup);

const brand = { id: "b", name: "Example Dental", domain: "a.example", crawl: null } as Brand;
const question = (id: string, pinned = false): Question => ({
  id,
  text: `Question ${id}?`,
  status: "active",
  is_branded: false,
  topic: null,
  own: false,
  pinned,
  counts_from: null,
});
const answer = (prompt: string, engine: string, mentioned: boolean | null, run_no = 1): Result => ({
  prompt_id: prompt,
  question: `Question ${prompt}?`,
  funnel_stage: "decision",
  is_branded: false,
  engine,
  run_no,
  status: mentioned === null ? "queued" : "succeeded",
  read: mentioned !== null,
  error_code: null,
  answer: mentioned === null ? null : "An answer.",
  answered_at: null,
  model_id: "m-1",
  mentioned,
  rank: mentioned ? 1 : null,
  sentiment: null,
  businesses: mentioned === false ? [{ name: "Rival Dental", is_own: false, rank: 1 }] : [],
  sources: [],
});

describe("AI Queries numbers", () => {
  it("matches the server's Wilson band", () => {
    // 3 of 10: 10.8%–60.3%, as stats.wilson gives.
    const [low, high] = wilson(3, 10);
    expect(low).toBeCloseTo(10.78, 1);
    expect(high).toBeCloseTo(60.32, 1);
    expect(wilson(0, 0)).toEqual([0, 100]);
  });

  it("counts a question once, named on any engine, and never a re-run", () => {
    const results = [
      answer("a", "chatgpt", true),
      answer("a", "gemini", false),
      answer("b", "chatgpt", false),
      answer("b", "chatgpt", true, 2), // A re-run that named the brand: shown, not counted.
      answer("c", "chatgpt", null),
    ];
    const table = rows(results, [question("a"), question("b"), question("c")], null);
    expect(table.map((r) => r.mentioned)).toEqual([true, false, null]);
    expect(table[1]?.rerun).toBe(true);
    expect(table.map((r) => r.failed)).toEqual([false, false, false]);
    const failed = { ...answer("d", "chatgpt", null), status: "failed" as const };
    expect(rows([failed], [question("d")], null)[0]).toMatchObject({
      failed: true,
      mentioned: null,
    });
    expect(table[1]?.instead).toEqual([{ name: "Rival Dental", kind: "brand" }]);
    expect(summary(table)).toMatchObject({ k: 1, n: 2 });
    // The engine filter: on Gemini only, question a was not named.
    expect(rows(results, [question("a")], "gemini")[0]?.mentioned).toBe(false);
  });

  it("orders by a stated rule of thumb", () => {
    expect(impact(true, "decision", false)).toBe("High");
    expect(impact(false, "awareness", true)).toBe("Medium");
    expect(impact(false, "decision", true)).toBe("High");
    expect(impact(false, "decision", false)).toBe("Low");
  });
});

describe("AI Queries screen", () => {
  const base = {
    brand,
    questions: {
      questions: [question("a", true)],
      limit: 15,
      ideas: [],
      can_measure: true,
      can_edit: true,
    },
    checks: [],
    claims: [],
    engines: ["chatgpt"],
    engine: null,
    left: 4,
    idempotencyKey: "k-123456789",
  };

  it("says when nothing is measured yet", () => {
    render(<QueriesView {...base} results={[]} lock={null} />);
    expect(screen.getByText("Not measured yet")).toBeDefined();
  });

  it("says when the answers are too old for the plan, not that nothing was measured", () => {
    render(
      <QueriesView {...base} brand={{ ...brand, results_hidden: true }} results={[]} lock={null} />,
    );
    expect(screen.getByText("Hidden on your plan")).toBeDefined();
    expect(screen.queryByText("Not measured yet")).toBeNull();
  });

  it("shows the rate, the band and the spot-check left", () => {
    render(<QueriesView {...base} results={[answer("a", "chatgpt", true)]} lock={null} />);
    expect(screen.getByText(/AI answers named you for 100% of your questions/)).toBeDefined();
    expect(screen.getByText(/95% band: 21%–100%/)).toBeDefined();
    expect(screen.getByRole("button", { name: /Spot-check pinned \(4 left\)/ })).toBeDefined();
    expect(screen.getByRole("button", { name: /Unpin: Question a\?/ })).toBeDefined();
  });

  it("locks pins and spot-checks on Free", () => {
    render(
      <QueriesView
        {...base}
        results={[answer("a", "chatgpt", false)]}
        lock={{ id: "starter", name: "Starter" }}
      />,
    );
    expect(screen.getByText(/one-time snapshot/)).toBeDefined();
    expect(screen.queryByRole("button", { name: /Pin/ })).toBeNull();
    expect(screen.getByRole("link", { name: /Spot-check pinned/ })).toBeDefined();
  });

  it("shows a load error, not an empty list", () => {
    render(<QueriesView {...base} results="error" lock={null} />);
    expect(screen.getByRole("alert").textContent).toMatch(/could not be loaded/);
  });

  it("shows claims with their evidence, contradicted first, and the checker's quality", () => {
    const claim = (
      id: string,
      verdict: "contradicted" | "supported" | null,
      quote: string | null,
    ) => ({
      id,
      claim: `Claim ${id}.`,
      type: "location",
      verdict,
      evidence_quote: quote,
      evidence_url: quote ? "https://a.example/contact" : null,
      question: "Question a?",
      engine: "chatgpt",
      answered_at: null,
    });
    render(
      <QueriesView
        {...base}
        results={[answer("a", "chatgpt", true)]}
        claims={[claim("x", "contradicted", "Our office is in Gulberg."), claim("y", null, null)]}
        lock={null}
      />,
    );
    fireEvent.click(screen.getByRole("tab", { name: "Accuracy Check" }));
    const card = screen.getByRole("region", { name: "Accuracy Check" });
    expect(within(card).getByText("1 contradicted")).toBeDefined();
    expect(within(card).getByText(/1 of 2 claims checked/)).toBeDefined();
    expect(within(card).getByRole("link", { name: "/contact" })).toBeDefined();
    expect(within(card).getByText(/Checker quality: not yet measured/)).toBeDefined();
  });

  it("tests a new query, and says what it uses and when it counts", async () => {
    const fresh = { ...question("b"), counts_from: "2026-12-28" };
    const questions = { ...base.questions, questions: [question("a"), fresh] };
    render(
      <QueriesView
        {...base}
        questions={questions}
        results={[answer("a", "chatgpt", true)]}
        lock={null}
      />,
    );
    expect(screen.getByText("New, not in score yet")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "+ Test new query" }));
    expect(screen.getByText("Uses 1 spot-check · 4 left this month")).toBeDefined();
    fireEvent.change(screen.getByLabelText("Your question"), { target: { value: "Open today?" } });
    fireEvent.click(screen.getByRole("button", { name: "Run on 1 engine" }));
    await waitFor(() => expect(testNewQuery).toHaveBeenCalled());
  });

  it("locks a new query on Free", () => {
    const lock = { id: "starter", name: "Starter" };
    render(<QueriesView {...base} results={[answer("a", "chatgpt", true)]} lock={lock} />);
    expect(screen.queryByLabelText("Your question")).toBeNull();
    expect(screen.getByRole("link", { name: /Test new query/ })).toBeDefined();
  });
});
