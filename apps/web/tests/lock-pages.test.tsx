import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";

import { LockedCard, LockedPage, LockNote } from "@/components/locks";
import { PriorityTag, StatusTag } from "@/components/tags";

afterEach(cleanup);

const starter = { id: "starter", name: "Starter" };

test("a locked page names the plan, what it gives and the way back", () => {
  render(
    <LockedPage title="Results" lock={starter} points={["A band around every result"]}>
      Why it matters.
    </LockedPage>,
  );
  expect(screen.getByRole("heading", { name: "Results starts on the Starter plan" })).toBeTruthy();
  expect(screen.getByText("A band around every result")).toBeTruthy();
  expect(screen.getByRole("link", { name: "Compare plans" }).getAttribute("href")).toBe(
    "/settings?tab=billing",
  );
  expect(screen.getByRole("link", { name: "Back to dashboard" })).toBeTruthy();
});

test("a feature no plan has offers no upgrade", () => {
  render(
    <LockedPage title="Results" lock={{ id: null, name: null }}>
      Why it matters.
    </LockedPage>,
  );
  expect(screen.queryByRole("link", { name: "Compare plans" })).toBeNull();
});

test("a locked card shows its plan and never a number", () => {
  render(
    <LockedCard title="Your Google data" lock={starter}>
      Visits and clicks.
    </LockedCard>,
  );
  const card = screen.getByRole("region", { name: "Your Google data, locked" });
  expect(card.textContent).toContain("Starter plan");
  expect(card.textContent).not.toMatch(/\d/);
});

test("the note on a partly locked screen leads to the plans", () => {
  render(<LockNote lock={starter}>Fixes start on Starter.</LockNote>);
  expect(screen.getByRole("link", { name: "See Starter" })).toBeTruthy();
});

test("tags say the status in words, not only in colour", () => {
  render(
    <>
      <PriorityTag priority="high" />
      <StatusTag status="in_progress" />
    </>,
  );
  expect(screen.getByText("High")).toBeTruthy();
  expect(screen.getByText("In progress")).toBeTruthy();
});
