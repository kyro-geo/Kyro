import { execFileSync } from "node:child_process";
import { join } from "node:path";

import { expect, test } from "@playwright/test";

import { confirmationLink, noSidewaysScroll, signUp } from "./helpers";

const ROOT = join(import.meta.dirname, "../../..");
const DATABASE_URL =
  process.env.DATABASE_URL ?? "postgresql://postgres:kyro-local-only@127.0.0.1:5432/postgres";

/** The way the team gives the first role (D-038). */
function grantRole(email: string, role: string) {
  execFileSync("uv", ["run", "python", "scripts/grant_admin.py", email, role], {
    cwd: ROOT,
    env: { ...process.env, DATABASE_URL },
  });
}

test("the admin console: 404 for a customer, then an owner sees and grants", async ({ page }) => {
  test.setTimeout(90_000);
  const email = `e2e-admin-${Date.now()}@example.test`;
  await signUp(page, email, `local-${crypto.randomUUID()}`);
  await page.goto(await confirmationLink(email));
  await expect(page.getByRole("heading", { name: "Add your website" })).toBeVisible();

  // A customer finds nothing here: the console does not show that it exists.
  const missing = await page.goto("/admin");
  expect(missing?.status()).toBe(404);

  grantRole(email, "owner");
  await page.goto("/admin");
  await expect(page.getByRole("heading", { name: "Kyro admin" })).toBeVisible();
  await expect(page.getByText("owner", { exact: true })).toBeVisible();
  await expect(page.getByRole("region", { name: "Open alerts" })).toBeVisible();

  // Credits through the ledger, audited with a fixed reason code.
  await page.goto(`/admin?tab=users&search=${encodeURIComponent(email)}`);
  await page.getByLabel(`Credits for ${email}`).fill("5");
  await page.getByRole("combobox", { name: "Reason" }).selectOption("test");
  await page.getByRole("button", { name: "Grant", exact: true }).click();
  await expect(page.getByText("Done. The change is in the audit log.")).toBeVisible();
  await page.goto("/admin?tab=audit");
  await expect(page.getByRole("cell", { name: "credits.grant" }).first()).toBeVisible();

  await page.setViewportSize({ width: 360, height: 800 });
  for (const tab of ["overview", "users", "spend", "jobs", "flags", "audit", "tickets"]) {
    await page.goto(`/admin?tab=${tab}`);
    await noSidewaysScroll(page);
  }
});
