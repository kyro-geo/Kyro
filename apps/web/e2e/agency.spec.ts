import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { join } from "node:path";

import { expect, test } from "@playwright/test";

import { confirmationLink, noSidewaysScroll, signUp } from "./helpers";

/** New names for each run: one website gets one free scan (BR-51). They never exist (RFC 2606). */
const RUN = Date.now();
const FIRST = `first-clinic-${RUN}.example`;
const SECOND = `second-shop-${RUN}.example`;
const ROOT = join(import.meta.dirname, "../../..");

/** FT-113: an Agency account adds a second brand through setup, switches, and deletes one after
 * typing its domain. Pro and the others see Add brand locked (FR-10.13). */
test("agency brands: add, switch and delete", async ({ page }, testInfo) => {
  test.setTimeout(150_000);
  const shot = (name: string) =>
    page.screenshot({ path: testInfo.outputPath(`${name}.png`), fullPage: true });
  const email = `e2e-agency-${Date.now()}@example.test`;
  await signUp(page, email, `local-${crypto.randomUUID()}`);
  await page.goto(await confirmationLink(email));

  // The first brand, set up far enough for the dashboard.
  await page.getByLabel("Website").fill(FIRST);
  await page.getByRole("button", { name: "Analyze" }).click();
  await expect(page.getByRole("heading", { name: "Tell us about your business" })).toBeVisible({
    timeout: 60_000,
  });
  await page.getByLabel("Business name").fill("First Clinic");
  await page.getByLabel("What you are, in the plural").fill("clinics");
  await page.getByRole("button", { name: "Looks right, continue" }).click();
  // Free asks the 10 recommended questions as they are (FR-2.12, D-138).
  await expect(page.getByText(/Choosing others and writing your own need a paid/)).toBeVisible();
  await expect(
    page.getByRole("list", { name: "Recommended questions" }).getByRole("listitem"),
  ).toHaveCount(10);
  await expect(page.getByRole("checkbox")).toHaveCount(0);
  await noSidewaysScroll(page);
  await shot("free-questions");
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("link", { name: "Skip for now" }).click();
  await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();

  // Every screen that Free lacks says which plan has it (FR-10.14, FT-114).
  for (const [path, title] of [
    ["/competitors", "Competitors starts on the Starter plan"],
    ["/results", "Results starts on the Starter plan"],
  ] as const) {
    await page.goto(path);
    await expect(page.getByRole("heading", { name: title })).toBeVisible();
  }
  await page.goto("/dashboard");
  await expect(page.getByRole("link", { name: "Export PDF. Needs Starter." })).toBeVisible();

  // A one-brand plan: Add brand is locked.
  await page.getByText("First Clinic", { exact: true }).first().click();
  await expect(page.getByRole("link", { name: /Add brand.*bigger plan/ })).toBeVisible();

  // FR-8.3: the report needs Starter; on Agency its white-label option removes Kyro's name
  // (FT-44). The white-label refusal off Agency is tested in supabase/tests/test_report.py.
  // A new account is on Free, which sees the lock.
  await page.goto("/report?white_label=1");
  await expect(page.getByRole("link", { name: "Compare plans" })).toBeVisible();

  execFileSync(
    "docker",
    // prettier-ignore
    ["compose", "-f", "infra/docker-compose.yml", "exec", "-T", "db", "psql", "-U", "postgres",
     "-h", "127.0.0.1", "-q", "-v", `email=${email}`],
    { cwd: ROOT, input: readFileSync(join(import.meta.dirname, "agency.sql")) },
  );

  await page.goto("/report");
  await expect(page.getByRole("button", { name: "Save as PDF" })).toBeVisible();
  await page.getByRole("link", { name: "White label" }).click();
  await expect(page.getByText("Prepared with Kyro")).toHaveCount(0);
  await expect(page.getByRole("heading", { name: /First Clinic/ })).toBeVisible();
  await shot("report-white-label");

  await page.goto("/settings?tab=brands");
  await expect(page.getByText("1 of 5", { exact: true })).toBeVisible();
  await page.getByRole("link", { name: "+ Add brand" }).click();
  await expect(page.getByRole("heading", { name: "Add a brand" })).toBeVisible();
  await page.getByLabel("Website").fill(SECOND);
  await page.getByRole("button", { name: "Analyze" }).click();
  await expect(page.getByRole("heading", { name: "Tell us about your business" })).toBeVisible({
    timeout: 60_000,
  });
  await page.getByLabel("Business name").fill("Second Shop");
  await page.getByLabel("What you are, in the plural").fill("shops");
  await page.getByRole("button", { name: "Looks right, continue" }).click();
  await page.getByRole("button", { name: "Save and continue" }).click();
  await page.getByRole("link", { name: "Skip for now" }).click();
  await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();

  // The switcher lists both and goes back to the first.
  await page.getByText("Second Shop", { exact: true }).first().click();
  await expect(page.getByText("Brands · 2 of 5")).toBeVisible();
  await shot("switcher");
  await page.getByRole("button", { name: /^First Clinic/ }).click();
  await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();
  await expect(page.getByText("First Clinic", { exact: true }).first()).toBeVisible();

  await page.goto("/settings?tab=brands");
  await expect(page.getByText("2 of 5", { exact: true })).toBeVisible();
  await shot("brands");
  await page.setViewportSize({ width: 360, height: 800 });
  await noSidewaysScroll(page);
  await page.setViewportSize({ width: 1280, height: 800 });

  // Deleting needs the exact domain.
  const row = page.getByRole("row", { name: /Second Shop/ });
  await row.getByText("Delete", { exact: true }).click();
  await row.getByLabel(`Type ${SECOND} to confirm`).fill("wrong.example");
  await row.getByRole("button", { name: "Delete brand" }).click();
  await expect(row.getByRole("alert")).toContainText(SECOND);
  await row.getByLabel(`Type ${SECOND} to confirm`).fill(SECOND);
  await row.getByRole("button", { name: "Delete brand" }).click();
  await expect(page.getByText("The brand is deleted.")).toBeVisible();
  await expect(page.getByText("1 of 5", { exact: true })).toBeVisible();
  await expect(page.getByRole("row", { name: /Second Shop/ })).toHaveCount(0);
});
