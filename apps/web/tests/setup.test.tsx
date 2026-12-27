import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

import { QuestionsForm } from "@/app/setup/forms";
import type { QuestionList } from "@/lib/api";

const save = vi.hoisted(() => vi.fn(async () => ({})));
vi.mock("@/app/setup/actions", () => ({ saveQuestions: save }));
afterEach(cleanup);

const question = (id: string, text: string, topic: string | null, own = false) => ({
  id,
  text,
  topic,
  own,
  status: "suggested" as const,
  is_branded: false,
  pinned: false,
  counts_from: null,
});
const list: QuestionList = {
  questions: [question("1", "Who is the best?", "Finding"), question("2", "How much?", "Prices")],
  ideas: [
    { text: "Who is new?", topic: "Finding" },
    { text: "Who is cheap?", topic: "Prices" },
  ],
  limit: 3,
  can_measure: true,
  can_edit: true,
};
const box = (name: string) => screen.getByRole<HTMLInputElement>("checkbox", { name });

it("chooses the plan's questions and stops at the limit", () => {
  render(<QuestionsForm brand="b" list={list} />);
  expect(screen.getByText("2 / 3 selected")).toBeDefined();
  expect(box("Ask: Who is new?").checked).toBe(false);
  fireEvent.click(screen.getByRole("button", { name: "Select all in Finding" }));
  expect(screen.getByText("3 / 3 selected")).toBeDefined();
  expect(screen.getByText(/Your plan is full/)).toBeDefined();
  expect(box("Ask: Who is cheap?").disabled).toBe(true);
  fireEvent.click(screen.getByRole("button", { name: "Deselect all in Finding" }));
  expect(screen.getByText("1 / 3 selected")).toBeDefined();
});

it("sends the chosen questions with their topics, and the owner's own", async () => {
  render(<QuestionsForm brand="b" list={list} />);
  fireEvent.click(box("Ask: How much?"));
  const typed = screen.getByLabelText("Add a question to Prices");
  fireEvent.change(typed, { target: { value: "Who takes instalments?" } });
  // Enter adds the question. It must not send the form, which starts the measurement.
  fireEvent.keyDown(typed, { key: "Enter" });
  expect(save).not.toHaveBeenCalled();
  expect(screen.getByText("yours")).toBeDefined();
  fireEvent.click(screen.getByRole("button", { name: "Run analysis" }));
  await vi.waitFor(() => expect(save).toHaveBeenCalled());
  const form = (save.mock.calls as unknown as [unknown, FormData][])[0]![1];
  expect(form.getAll("question")).toEqual(["Who is the best?", "Who takes instalments?"]);
  expect(form.getAll("topic")).toEqual(["Finding", "Prices"]);
});
