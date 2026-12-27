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

/** One statement on the database, for data the browser cannot make (an alert). */
function sql(statement: string) {
  execFileSync(
    "uv",
    [
      "run",
      "python",
      "-c",
      "import psycopg, sys; psycopg.connect(sys.argv[1], autocommit=True).execute(sys.argv[2])",
      DATABASE_URL,
      statement,
    ],
    { cwd: ROOT },
  );
}

test("the admin console: 404 for a customer, then an owner sees and grants", async ({
  page,
}, testInfo) => {
  test.setTimeout(90_000);
  const email = `e2e-admin-${Date.now()}@example.test`;
  await signUp(page, email, `local-${crypto.randomUUID()}`);
  await page.goto(await confirmationLink(email));
  await expect(page.getByRole("heading", { name: "Add your website" })).toBeVisible();

  // A customer finds nothing here: the console does not show that it exists.
  const missing = await page.goto("/admin");
  expect(missing?.status()).toBe(404);
  // The menu links to the console only for the team: once in the side menu, once in the small one.
  await page.goto("/help");
  await expect(page.locator('a[href="/admin"]')).toHaveCount(0);

  grantRole(email, "owner");
  await page.goto("/help");
  await expect(page.locator('a[href="/admin"]')).toHaveCount(2);
  await page.goto("/admin");
  await expect(page.getByRole("heading", { name: "Kyro admin" })).toBeVisible();
  await expect(page.getByText("owner", { exact: true })).toBeVisible();
  await expect(page.getByRole("region", { name: "Open alerts" })).toBeVisible();

  // Resolving an alert: the API answers 204, which the page must read as success.
  const key = `e2e-${Date.now()}`;
  sql(`select private.raise_alert('test_alert', '${key}', 'A test alert.')`);
  await page.goto("/admin");
  await page.getByRole("button", { name: `Resolve test_alert ${key}` }).click();
  await expect(page.getByText("Done. The change is in the audit log.")).toBeVisible();
  await expect(page.getByRole("button", { name: `Resolve test_alert ${key}` })).toHaveCount(0);

  // Credits through the ledger, audited with a fixed reason code.
  await page.goto(`/admin?tab=users&search=${encodeURIComponent(email)}`);
  await page.getByLabel(`Credits for ${email}`).fill("5");
  await page.getByRole("combobox", { name: "Reason" }).selectOption("test");
  await page.getByRole("button", { name: "Grant", exact: true }).click();
  await expect(page.getByText("Done. The change is in the audit log.")).toBeVisible();
  await page.goto("/admin?tab=audit");
  await expect(page.getByRole("cell", { name: "credits.grant" }).first()).toBeVisible();

  // A question to the team, its answer, and its status (FR-8.7, FT-32).
  const question = `Can you help me? ${key}`;
  await page.goto("/help");
  await page.getByRole("textbox", { name: "Your question" }).fill(question);
  await page.getByRole("button", { name: "Send to the team" }).click();
  await expect(page.getByText("Waiting for the team")).toBeVisible();
  await page.goto("/admin?tab=tickets");
  const ticket = page.getByRole("article", { name: `Ticket: ${question}` });
  await ticket.getByLabel("Your answer").fill("Yes.\nTry it now.");
  await ticket.getByRole("button", { name: "Send answer" }).click();
  await expect(page.getByText("Done. The change is in the audit log.")).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath("tickets-admin.png"), fullPage: true });
  await page.goto("/help");
  await expect(page.getByText("Answered", { exact: true })).toBeVisible();
  await expect(page.getByText("Try it now.")).toBeVisible();
  await page.setViewportSize({ width: 360, height: 800 });
  await noSidewaysScroll(page);
  await page.screenshot({ path: testInfo.outputPath("help-phone.png"), fullPage: true });
  await page.setViewportSize({ width: 1280, height: 800 });

  // A viewer reads, and sees no button that changes anything.
  grantRole(email, "viewer");
  sql(`select private.raise_alert('test_alert', '${key}-2', 'A test alert.')`);
  await page.goto("/admin");
  await expect(page.getByText("viewer", { exact: true })).toBeVisible();
  await expect(page.getByText(`${key}-2`)).toBeVisible();
  await expect(page.getByRole("button", { name: /Resolve/ })).toHaveCount(0);
  await page.goto(`/admin?tab=users&search=${encodeURIComponent(email)}`);
  await expect(page.getByRole("button", { name: "Grant", exact: true })).toHaveCount(0);
  sql(`update ops_alerts set resolved_at = now() where key = '${key}-2'`);

  await page.setViewportSize({ width: 360, height: 800 });
  for (const tab of ["overview", "users", "spend", "jobs", "flags", "audit", "tickets"]) {
    await page.goto(`/admin?tab=${tab}`);
    await noSidewaysScroll(page);
  }
});
