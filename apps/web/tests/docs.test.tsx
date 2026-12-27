import { readdirSync } from "node:fs";

import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import ArticlePage from "@/app/(public)/blog/[slug]/page";
import BlogPage from "@/app/(public)/blog/page";
import DocPage from "@/app/(public)/docs/[slug]/page";
import type { Method } from "@/lib/api";
import { ARTICLES } from "@/lib/articles";
import { DOCS, NO_GUARANTEE } from "@/lib/docs";

import { CATALOG } from "./catalog";

const METHOD: Method = {
  version: "test",
  confidence: 0.95,
  cvi_weights: { measured: 0.5, readiness: 0.35, google: 0.15 },
  rerun_low: 0.2,
  rerun_high: 0.8,
  forecast_after_weeks: 6,
  validated: false,
};
const api = vi.hoisted(() => ({ catalog: null as unknown, method: null as unknown }));
vi.mock("@/lib/api", () => ({
  publicCatalog: async () => api.catalog,
  publicMethod: async () => api.method,
}));
vi.mock("next/navigation", () => ({
  notFound: () => {
    throw new Error("NEXT_NOT_FOUND");
  },
}));

afterEach(cleanup);

const doc = async (slug: string) =>
  render(await DocPage({ params: Promise.resolve({ slug }) } as never));

// FR-9.5 and BR-T10: every section is reachable and carries the no-guarantee statement.
test.each(DOCS.map((d) => d.slug))(
  "documentation page %s has the BR-27 statement",
  async (slug) => {
    api.catalog = CATALOG;
    api.method = METHOD;
    await doc(slug);
    expect(document.body.textContent).toContain(NO_GUARANTEE);
    expect(screen.getByRole("navigation", { name: "Documentation" })).toBeTruthy();
  },
);

test("the five SRS sections are all there", () => {
  expect([...new Set(DOCS.map((d) => d.group))]).toEqual([
    "Getting started",
    "Measure",
    "Improve",
    "Account",
    "Guides",
  ]);
});

test("plans, credits and weights come from the configuration (D-082)", async () => {
  api.catalog = CATALOG;
  api.method = METHOD;
  await doc("plans-and-credits");
  expect(document.body.textContent).toContain("Starter ($19 or Rs 3,999 a month)");
  expect(document.body.textContent).toContain(
    "A paid plan is active as soon as its payment is confirmed.",
  );
  cleanup();
  await doc("credits-and-limits");
  expect(document.body.textContent).toContain("Rewrite a section: 2 credits.");
  expect(document.body.textContent).toContain("10 credits for $5 or Rs 1,400, valid for 12 months");
  expect(document.body.textContent).toContain("between 20% and 80%");
  cleanup();
  await doc("cvi");
  expect(document.body.textContent).toContain("50% Measured");
  expect(document.body.textContent).toContain("design defaults");
});

test("without the API, no number is invented", async () => {
  api.catalog = null;
  api.method = null;
  for (const slug of ["plans-and-credits", "credits-and-limits", "cvi"]) {
    await doc(slug);
    expect(document.body.textContent).toContain("could not be loaded");
    expect(document.body.textContent).not.toMatch(/\$\d|Rs \d|\d+%(?! Wilson)/);
    cleanup();
  }
});

test("the pages say what exists today, and what does not", async () => {
  api.catalog = CATALOG;
  api.method = METHOD;
  await doc("competitors");
  expect(document.body.textContent).toContain("Keyword tables are not available yet");
  cleanup();
  for (const slug of ["blog-writer", "off-site"]) {
    await doc(slug);
    expect(document.body.textContent).not.toMatch(/not available yet|not built/i);
    cleanup();
  }
});

test("steps are a numbered list, and every page has a one-line summary", async () => {
  await doc("quick-start");
  expect(document.querySelectorAll("article ol > li").length).toBeGreaterThan(4);
  for (const d of DOCS) expect(d.about.length, d.slug).toBeLessThan(90);
});

test("Page Builder says Kyro never publishes and charges only delivered pages", async () => {
  await doc("page-builder");
  expect(document.body.textContent).toContain("Kyro never publishes the pages");
  expect(document.body.textContent).toContain("charged only for pages delivered");
  expect(document.body.textContent).not.toContain("Not available yet");
});

test("an unknown documentation page is the 404 page", async () => {
  await expect(doc("nope")).rejects.toThrow("NEXT_NOT_FOUND");
});

test("articles have their own route, date and reading time (FR-9.7)", async () => {
  expect(new Set(ARTICLES.map((a) => a.slug)).size).toBe(ARTICLES.length);
  // D-082: the day each one was published here, not the prototype's dates.
  for (const a of ARTICLES) expect(["2026-12-23", "2026-12-27"]).toContain(a.published);
  for (const a of ARTICLES) expect(a.excerpt.length, a.slug).toBeLessThanOrEqual(170);
  render(await BlogPage({ searchParams: Promise.resolve({}) } as never));
  expect(screen.getAllByRole("link", { name: /min read/ })).toHaveLength(ARTICLES.length);
  cleanup();
  render(await BlogPage({ searchParams: Promise.resolve({ category: "Guides" }) } as never));
  const guides = ARTICLES.filter((a) => a.category === "Guides").length;
  expect(screen.getAllByRole("link", { name: /min read/ })).toHaveLength(guides);
  cleanup();
  const first = ARTICLES[0]!;
  render(await ArticlePage({ params: Promise.resolve({ slug: first.slug }) } as never));
  expect(screen.getByRole("heading", { level: 1 }).textContent).toBe(first.title);
  expect(document.body.textContent).toContain("27 Dec 2026");
  // The facts can be checked: every source is an https link, and the first article names some.
  expect(screen.getByRole("heading", { name: "Sources" })).toBeTruthy();
  for (const s of ARTICLES.flatMap((a) => a.sources ?? [])) expect(s.url).toMatch(/^https:\/\//);
  await expect(ArticlePage({ params: Promise.resolve({ slug: "nope" }) } as never)).rejects.toThrow(
    "NEXT_NOT_FOUND",
  );
});

test("the contents of every article lead to its headings (D-141)", async () => {
  for (const a of ARTICLES) {
    render(await ArticlePage({ params: Promise.resolve({ slug: a.slug }) } as never));
    const links = within(screen.getByRole("navigation", { name: "In this article" }))
      .getAllByRole("link")
      .map((link) => link.getAttribute("href")!.slice(1));
    expect(links.length, a.slug).toBeGreaterThan(0);
    expect(new Set(links).size, a.slug).toBe(links.length);
    for (const id of links) expect(document.getElementById(id)?.tagName, id).toBe("H2");
    cleanup();
  }
});

test("every article has its own cover, and no cover is left over (D-137)", () => {
  expect(readdirSync("public/blog").sort()).toEqual(ARTICLES.map((a) => `${a.slug}.webp`).sort());
});

test("no prototype sample business appears on the public site", () => {
  const text = JSON.stringify([
    ARTICLES,
    DOCS.map((d) => d.body({ catalog: CATALOG, method: METHOD })),
  ]);
  expect(text).not.toMatch(/Zafar|Northwind/i);
});

test("the weekly email page names the plans that include it and how to stop it (D-084)", async () => {
  api.catalog = CATALOG;
  await doc("weekly-email");
  const text = document.body.textContent ?? "";
  expect(text).toContain("Included on Starter, Pro and Agency.");
  expect(text).toContain("No visible change yet");
  expect(text).toContain("one-click unsubscribe");
});
