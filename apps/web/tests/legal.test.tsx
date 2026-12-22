import { cleanup, render, screen } from "@testing-library/react";
import type { ReactElement } from "react";
import { afterEach, expect, test } from "vitest";

import CookiesPage from "@/app/(public)/cookies/page";
import PrivacyPage from "@/app/(public)/privacy/page";
import RefundsPage from "@/app/(public)/refunds/page";
import TermsPage from "@/app/(public)/terms/page";

afterEach(cleanup);

const PAGES: [string, () => ReactElement][] = [
  ["Terms of Service", TermsPage],
  ["Privacy Policy", PrivacyPage],
  ["Refund Policy", RefundsPage],
  ["Cookie notice", CookiesPage],
];

test.each(PAGES)("%s is marked as a draft for the team's review", (title, Page) => {
  render(<Page />);
  expect(screen.getByRole("heading", { level: 1, name: title })).toBeTruthy();
  expect(screen.getByRole("note").textContent).toContain("Draft: to be reviewed by the team.");
  expect(screen.getByRole("note").textContent).toContain("test mode");
});

test("the legal entity is a placeholder, never an invented name (Q-004)", () => {
  for (const [, Page] of PAGES) {
    const { container, unmount } = render(<Page />);
    const text = container.textContent ?? "";
    expect(text).not.toMatch(/\b(Ltd|LLC|Pvt|Inc)\b/);
    unmount();
  }
  render(<TermsPage />);
  expect(document.body.textContent).toContain("[COMPANY LEGAL NAME]");
});

test("the terms state that no result is guaranteed (BR-27)", () => {
  render(<TermsPage />);
  expect(document.body.textContent).toMatch(/cannot guarantee rankings, mentions in AI answers/);
});

test("the cookie notice lists no tracking cookie", () => {
  render(<CookiesPage />);
  expect(document.body.textContent).toContain("no analytics, advertising or tracking");
  expect(screen.getAllByRole("row")).toHaveLength(4);
});
