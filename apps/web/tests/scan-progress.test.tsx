import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";

import { ScanProgress } from "@/app/setup/scan-progress";
import type { CrawlStatus } from "@/lib/api";

afterEach(cleanup);

const crawl = (more: Partial<CrawlStatus>) => ({ status: "running", ...more }) as CrawlStatus;

test("shows the step, how much of it is done and the page read last", () => {
  const progress = { stage: "reading", done: 34, total: 100, page: "/about" } as const;
  render(<ScanProgress crawl={crawl({ progress })} />);
  expect(screen.getByRole("status").textContent).toBe("Step 2 of 4: Reading your pages.");
  expect(screen.getByText("34 of 100 pages found so far")).toBeDefined();
  expect(screen.getByText("/about")).toBeDefined();
  expect(screen.getByRole("progressbar")).toHaveProperty("value", 12);
});

test("never shows a finished bar while it works", () => {
  const progress = { stage: "saving", done: 3733, total: 3733, page: null } as const;
  render(<ScanProgress crawl={crawl({ progress })} />);
  expect(screen.getByRole("progressbar")).toHaveProperty("value", 99);
});

test("invents no number before the scan reports", () => {
  const { rerender } = render(<ScanProgress crawl={crawl({ status: "queued" })} />);
  expect(screen.getByRole("status").textContent).toBe("Waiting to start…");
  rerender(<ScanProgress crawl={crawl({ progress: null })} />);
  expect(screen.getByRole("status").textContent).toBe("Working…");
  expect(screen.queryByRole("progressbar")).toBeNull();
});
