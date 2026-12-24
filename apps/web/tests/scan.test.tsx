import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ScanView } from "@/app/scan/view";
import type { Brand, SiteReadiness } from "@/lib/api";
import { groups, verdict } from "@/lib/scan";

vi.mock("@/app/scan/actions", () => ({ scanAgain: vi.fn() }));
afterEach(cleanup);

const brand = { id: "b", name: "Example Dental", domain: "a.example", crawl: null } as Brand;
const check = (id: string, points: number, max_points: number) => ({
  id,
  category: "x",
  label: `Check ${id}`,
  points,
  max_points,
  detail: `Detail ${id}.`,
});
const readiness: SiteReadiness = {
  score: 52,
  band: "foundation",
  pages_read: 8,
  computed_at: "2026-12-18T10:00:00Z",
  checks: [
    check("faq", 0, 15),
    check("llms_txt", 0, 0),
    check("bots", 3, 3),
    check("word_count", 20, 25),
    check("structured_data", 8, 15),
  ],
};

describe("Website Scan", () => {
  it("labels points plainly", () => {
    expect(verdict(check("a", 20, 25))).toBe("Pass");
    expect(verdict(check("a", 8, 15))).toBe("Partly");
    expect(verdict(check("a", 0, 15))).toBe("Needs fixing");
    expect(verdict(check("a", 0, 0))).toBe("Not scored");
  });

  it("puts eligibility first, informational checks last", () => {
    const { eligibility, content } = groups(readiness.checks);
    expect(eligibility.map((c) => c.id)).toEqual(["bots", "structured_data", "llms_txt"]);
    expect(content.map((c) => c.id)).toEqual(["faq", "word_count"]);
  });

  it("shows each group, and names what is not checked", () => {
    render(<ScanView brand={brand} scanning={false} readiness={readiness} />);
    const eligibility = screen.getByRole("region", { name: /^Eligibility/ });
    expect(within(eligibility).getByText("Check bots")).toBeDefined();
    expect(within(eligibility).getByText(/Not checked yet: XML sitemap/)).toBeDefined();
    expect(screen.getByText("52/100")).toBeDefined();
    expect(screen.getByText("Pages the crawler could read")).toBeDefined();
  });

  it("has empty, scanning and error states", () => {
    const { rerender } = render(<ScanView brand={brand} scanning={false} readiness={null} />);
    expect(screen.getByText("Not checked yet")).toBeDefined();
    rerender(<ScanView brand={brand} scanning readiness={null} />);
    expect(screen.getByRole("button", { name: "Scanning…" })).toHaveProperty("disabled", true);
    rerender(<ScanView brand={brand} scanning={false} readiness="error" />);
    expect(screen.getByRole("alert").textContent).toMatch(/could not be loaded/);
  });
});
