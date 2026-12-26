import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import Landing from "@/app/(public)/page";

import { CATALOG } from "./catalog";

const catalog = vi.hoisted(() => ({ value: null as unknown }));
vi.mock("@/lib/api", () => ({ publicCatalog: async () => catalog.value }));

afterEach(cleanup);

async function draw(params: Record<string, string> = {}) {
  render(await Landing({ searchParams: Promise.resolve(params) } as never));
}

test("the demo is labelled sample and shows no invented score or count (D-082)", async () => {
  catalog.value = CATALOG;
  await draw();
  const samples = screen.getAllByText("Sample: no real data");
  expect(samples).toHaveLength(4);
  for (const label of samples) {
    const text = label.parentElement!.textContent!.replace("95%", "");
    expect(text).not.toMatch(/\d/);
  }
});

test("the hero, trial line and engines come from the configuration (FR-9.1)", async () => {
  catalog.value = CATALOG;
  await draw();
  expect(screen.getByRole("heading", { level: 1 }).textContent).toBe(
    "Get your brand into AI answers",
  );
  expect(document.body.textContent).toContain("14-day Starter trial, no card needed");
  expect(document.body.textContent).toContain("Measured on Gemini · ChatGPT · Perplexity · Claude");
  expect(screen.getAllByRole("button", { name: "Analyze my website" })).toHaveLength(1);
});

test("the URL box sends the address to sign-up (FR-9.3)", async () => {
  catalog.value = CATALOG;
  await draw();
  const box = screen.getAllByLabelText("Your website")[0] as HTMLInputElement;
  expect(box.name).toBe("site");
  expect(box.form?.getAttribute("action")).toBe("/signup");
  expect(box.form?.getAttribute("method")).toBe("get");
});

test("pricing follows the toggles in the address", async () => {
  catalog.value = CATALOG;
  await draw({ currency: "USD", period: "year" });
  expect(document.body.textContent).toContain("$190 /year");
});

test("without the API the page still opens and shows no price", async () => {
  catalog.value = null;
  await draw();
  expect(screen.getByRole("alert").textContent).toContain("Prices could not be loaded");
  expect(document.body.textContent).not.toMatch(/\$\d|Rs \d/);
  expect(document.body.textContent).not.toMatch(/\d+-day/);
});

test("no promise of rankings, traffic or customers (BR-27)", async () => {
  catalog.value = CATALOG;
  await draw();
  const text = document.body.textContent!.toLowerCase();
  expect(text).not.toMatch(/guarantee(d)? (more|top)|will rank|boost your traffic|\+\d+ ?(pts|%)/);
  expect(text).toContain("never promises rankings, traffic or customers");
});

test("the walk-through shows one step at a time and can be paused", async () => {
  catalog.value = CATALOG;
  await draw();
  expect(screen.getByRole("heading", { name: "Crawl your site" })).toBeTruthy();
  expect(screen.queryByRole("heading", { name: "Track what changed" })).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Step 4: Track" }));
  expect(screen.getByRole("heading", { name: "Track what changed" })).toBeTruthy();
  // Choosing a step stops the walk-through, so the text does not change while it is read.
  fireEvent.click(screen.getByRole("button", { name: "Play demo" }));
  expect(screen.getByRole("button", { name: "Pause demo" })).toBeTruthy();
});
