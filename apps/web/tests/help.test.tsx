import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import { HelpView } from "@/app/help/view";
import type { SupportTicket } from "@/lib/api";

const { askTeam, writeBack } = vi.hoisted(() => ({
  askTeam: vi.fn(async () => ({ done: "Sent to the Kyro team." })),
  writeBack: vi.fn(async () => ({ error: "This question is closed. Ask a new one." })),
}));
vi.mock("@/app/help/actions", () => ({ askTeam, writeBack }));

afterEach(cleanup);

const ticket: SupportTicket = {
  id: "t1",
  question: "<b>Why</b> two charges?",
  status: "answered",
  created_at: "2026-12-25T10:00:00Z",
  messages: [
    { author: "team", body: "One was\na hold.", created_at: "2026-12-25T11:00:00Z" },
    { author: "user", body: "Thanks", created_at: "2026-12-25T12:00:00Z" },
  ],
};

test("asks the team and says that it was sent", async () => {
  render(<HelpView tickets={[]} />);
  expect(screen.getByText("You have not asked anything yet.")).toBeDefined();
  fireEvent.change(screen.getByLabelText("Your question"), { target: { value: "Help me" } });
  fireEvent.click(screen.getByRole("button", { name: "Send to the team" }));
  await waitFor(() => expect(screen.getByRole("status").textContent).toContain("Sent"));
  expect(askTeam).toHaveBeenCalled();
});

test("shows the status, the answer as plain text, and why a message was refused", async () => {
  render(<HelpView tickets={[ticket]} />);
  expect(screen.getByText("Answered")).toBeDefined();
  expect(screen.getAllByText("<b>Why</b> two charges?").length).toBeGreaterThan(0);
  expect(screen.getByText("Kyro team")).toBeDefined();
  fireEvent.change(screen.getByLabelText("Add to this question"), { target: { value: "And?" } });
  fireEvent.click(screen.getByRole("button", { name: "Send" }));
  await waitFor(() => expect(screen.getByRole("alert").textContent).toContain("closed"));
});

test("a closed question takes no more text, and a failure is not an empty list", () => {
  const { rerender } = render(<HelpView tickets={[{ ...ticket, status: "closed" }]} />);
  expect(screen.queryByLabelText("Add to this question")).toBeNull();
  rerender(<HelpView tickets="error" />);
  expect(screen.getByRole("alert")).toBeDefined();
  expect(screen.queryByText("You have not asked anything yet.")).toBeNull();
});
