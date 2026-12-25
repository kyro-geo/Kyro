import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { Assistant } from "@/components/assistant";

const { askAssistant } = vi.hoisted(() => ({ askAssistant: vi.fn() }));
vi.mock("@/components/assistant-actions", () => ({ askAssistant }));

beforeEach(() => askAssistant.mockReset());
afterEach(cleanup);

function open() {
  render(<Assistant brand="b1" screen="results" left={5} />);
  fireEvent.click(screen.getByRole("button", { name: "Open Kyro assistant" }));
  return screen.getByRole("dialog", { name: "Kyro assistant" });
}

test("asks from a chip, shows the answer as plain text with its link and what is left", async () => {
  askAssistant.mockResolvedValue({
    ok: true,
    answer: "<b>Unclear</b> so far.",
    link: { title: "Results", href: "/results" },
    left: 1,
  });
  open();
  expect(document.activeElement).toBe(screen.getByLabelText("Ask the Kyro assistant"));
  fireEvent.click(screen.getByRole("button", { name: "Did my changes work?" }));
  expect(screen.getByText("Reading your data…")).toBeDefined();
  await waitFor(() => expect(screen.getByText(/<b>Unclear<\/b> so far\./)).toBeDefined());
  expect(screen.getByRole("link", { name: /Results/ }).getAttribute("href")).toBe("/results");
  expect(screen.getByText(/1 message left today\./)).toBeDefined();
  expect(askAssistant).toHaveBeenCalledWith("b1", "results", "Did my changes work?", []);
  // The next question carries the earlier one, so "why?" can be understood.
  fireEvent.change(screen.getByLabelText("Ask the Kyro assistant"), { target: { value: "Why?" } });
  fireEvent.click(screen.getByRole("button", { name: "Send" }));
  await waitFor(() => expect(askAssistant).toHaveBeenCalledTimes(2));
  expect(askAssistant).toHaveBeenLastCalledWith("b1", "results", "Why?", ["Did my changes work?"]);
});

test("says why there is no answer and offers the team", async () => {
  askAssistant.mockResolvedValue({ ok: false, message: "New ones start at 00:00 UTC." });
  open();
  fireEvent.click(screen.getByRole("button", { name: "Explain my score" }));
  await waitFor(() => expect(screen.getByText(/New ones start at 00:00 UTC/)).toBeDefined());
  expect(screen.getByRole("link", { name: /Ask the team/ }).getAttribute("href")).toBe("/help");
  expect(screen.getByRole("link", { name: "Talk to a person" })).toBeDefined();
});

test("Escape closes it and gives the focus back", () => {
  const panel = open();
  fireEvent.keyDown(panel, { key: "Escape" });
  expect(screen.queryByRole("dialog")).toBeNull();
  expect(document.activeElement).toBe(screen.getByRole("button", { name: "Open Kyro assistant" }));
});
