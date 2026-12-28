import { createHmac } from "node:crypto";

import { expect, test, type Page } from "@playwright/test";

import { confirmationLink, mailLink, noSidewaysScroll, signUp } from "./helpers";

async function signIn(page: Page, email: string, password: string) {
  await page.goto("/login");
  await page.getByLabel("Work email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/setup$/);
}

test("settings: profile, locks, and sign out everywhere", async ({ page, browser }, testInfo) => {
  test.setTimeout(90_000);
  const email = `e2e-settings-${Date.now()}@example.test`;
  const password = `local-${crypto.randomUUID()}`;
  await signUp(page, email, password);
  await page.goto(await confirmationLink(email));
  await expect(page.getByRole("heading", { name: "Add your website" })).toBeVisible();

  // Profile (FR-10.9): the country sets the currency.
  await page.goto("/settings");
  await expect(page.getByText("Free plan", { exact: true })).toBeVisible();
  await page.getByLabel("Full name").fill("Test Owner");
  await page.getByLabel("Country").selectOption("PK");
  await page.getByLabel("Time zone").selectOption("Asia/Karachi");
  await page.getByRole("button", { name: "Save changes" }).click();
  await expect(page.getByText("Profile saved.")).toBeVisible();
  await page.reload();
  await expect(page.getByLabel("Full name")).toHaveValue("Test Owner");
  await expect(page.getByText("Sets your default currency: PKR.")).toBeVisible();

  // Locks (FT-114): Free names the plan that unlocks Google data and the weekly email.
  await page.goto("/settings?tab=connections");
  await expect(
    page.getByRole("link", { name: /Connect Search Console\. Needs Starter/ }),
  ).toBeVisible();
  await expect(page.getByRole("link", { name: /Connect GitHub\. Needs Starter/ })).toBeVisible();
  await page.goto("/settings?tab=notifications");
  await expect(
    page.getByRole("region", { name: "Reports" }).getByRole("link", { name: "Starter" }).first(),
  ).toBeVisible();

  // Plan & billing and Usage (FR-10.5, FR-10.10, FR-10.11, D-074): test mode is labelled, the
  // plans come from the plans configuration, and nothing can be bought here (CI has no Stripe).
  await page.goto("/settings?tab=billing");
  await expect(page.getByText("Test mode: no real payments.")).toBeVisible();
  for (const name of ["Free", "Starter", "Pro", "Agency"]) {
    await expect(page.getByRole("region", { name, exact: true })).toBeVisible();
  }
  await expect(page.getByRole("region", { name: "Starter", exact: true })).toContainText("$19");
  await expect(page.getByRole("button", { name: "Choose Starter" })).toBeDisabled();
  await expect(page.getByText("Add-ons start on a paid plan.")).toBeVisible();
  await page.getByRole("link", { name: "PKR · Safepay" }).click();
  await expect(page.getByText("PKR payments are not open yet")).toBeVisible();
  await expect(page.getByRole("region", { name: "Starter", exact: true })).toContainText(
    "Rs 3,999",
  );
  await page.getByRole("link", { name: "Yearly · 2 months free" }).click();
  await expect(page.getByRole("region", { name: "Pro", exact: true })).toContainText("Rs 99,990");
  await page.goto("/settings?tab=usage");
  await expect(page.getByText("Tracked questions")).toBeVisible();
  await expect(page.getByText("No credits used yet.")).toBeVisible();

  // Email change (FR-10.9): links go to both addresses; the change needs both, then Settings again.
  const moved = email.replace("e2e-settings-", "e2e-moved-");
  await page.goto("/settings");
  await page.getByRole("textbox", { name: "Email" }).fill(moved);
  await page.getByRole("button", { name: "Save changes" }).click();
  await expect(page.getByText("Open both")).toBeVisible();
  await page.goto(await mailLink(email, "email_change"));
  await expect(page.getByText("Now open the link sent to your other address")).toBeVisible();
  await page.goto(await mailLink(moved, "email_change"));
  await expect(page.getByText("Your email address is changed.")).toBeVisible();
  await expect(page.getByRole("textbox", { name: "Email" })).toHaveValue(moved);

  // Security & data (FR-10.1, FR-10.19): a second device, then sign out everywhere.
  const phone = await browser.newContext({
    userAgent:
      "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1",
  });
  const other = await phone.newPage();
  await signIn(other, moved, password);
  await page.goto("/settings?tab=security");
  await expect(page.getByText("Safari on iPhone")).toBeVisible();
  await expect(page.getByRole("cell", { name: "Account created" })).toBeVisible();
  await page.screenshot({ path: testInfo.outputPath("security.png"), fullPage: true });
  await page.getByRole("button", { name: "Sign out everywhere" }).click();
  await expect(page.getByText("Every other session is signed out.")).toBeVisible();
  await expect(page.getByText("Safari on iPhone")).toHaveCount(0);
  // The other device is out at once, on its next request.
  await other.goto("/settings");
  await expect(other).toHaveURL(/\/login/);
  await phone.close();

  for (const { colorScheme, width } of [
    { colorScheme: "dark", width: 1280 },
    { colorScheme: "light", width: 360 },
  ] as const) {
    await page.emulateMedia({ colorScheme });
    await page.setViewportSize({ width, height: 800 });
    for (const tab of ["profile", "billing", "usage", "connections", "security"]) {
      await page.goto(`/settings?tab=${tab}`);
      await noSidewaysScroll(page);
      if (tab === "billing" || tab === "usage") {
        await page.screenshot({
          path: testInfo.outputPath(`${tab}-${colorScheme}-${width}.png`),
          fullPage: true,
        });
      }
    }
    await page.screenshot({
      path: testInfo.outputPath(`settings-${colorScheme}-${width}.png`),
      fullPage: true,
    });
  }
});

test("security & data: export my data, then delete the account", async ({ page }) => {
  test.setTimeout(60_000);
  const email = `e2e-delete-${Date.now()}@example.test`;
  const password = `local-${crypto.randomUUID()}`;
  await signUp(page, email, password);
  await page.goto(await confirmationLink(email));
  await expect(page.getByRole("heading", { name: "Add your website" })).toBeVisible();

  // Export (API-40, BR-17): one JSON file with the account's own rows.
  const exported = await page.request.get("/settings/export");
  expect(exported.status()).toBe(200);
  expect(exported.headers()["content-disposition"]).toContain("attachment");
  const body = (await exported.json()) as { account: { email: string } };
  expect(body.account.email).toBe(email);

  // Delete (FR-10.19): a wrong confirmation deletes nothing; the right one signs out.
  await page.goto("/settings?tab=security");
  await page.getByRole("button", { name: "Delete account" }).click();
  await page.getByLabel(/Type your email address to confirm/).fill("someone@else.example");
  await page.getByRole("button", { name: "Delete everything" }).click();
  await expect(page.getByText("That does not match. Type it exactly as shown.")).toBeVisible();
  await page.getByLabel(/Type your email address to confirm/).fill(email);
  await page.getByRole("button", { name: "Delete everything" }).click();
  await expect(page).toHaveURL(/\/login\?notice=deleted$/);
  await expect(page.getByText("Your account and its data are deleted.")).toBeVisible();
});

test("a forgotten password: the emailed link sets a new one", async ({ page }, testInfo) => {
  test.setTimeout(90_000);
  const email = `e2e-reset-${Date.now()}@example.test`;
  const [old, fresh] = [`local-${crypto.randomUUID()}`, `local-${crypto.randomUUID()}`];
  await signUp(page, email, old);
  await page.goto(await confirmationLink(email));
  await expect(page.getByRole("heading", { name: "Add your website" })).toBeVisible();
  // The name and the terms came with the sign-up (FR-10.1), so setup does not ask again.
  await expect(page.getByRole("checkbox", { name: /I agree/ })).toHaveCount(0);
  await page.goto("/settings");
  await expect(page.getByLabel("Full name")).toHaveValue("Ayesha Khan");
  await page.context().clearCookies();

  await page.goto("/reset-password");
  await expect(page).toHaveURL(/\/forgot-password\?notice=link$/);
  await page.goto("/login");
  await page.getByRole("link", { name: "Forgot password?" }).click();
  // The sign-in page has a field with the same name.
  await expect(page.getByRole("heading", { name: "Reset your password" })).toBeVisible();
  await page.getByLabel("Work email").fill(email);
  await page.getByRole("button", { name: "Send reset link" }).click();
  await expect(page.getByRole("heading", { name: "Check your email" })).toBeVisible();
  const link = await mailLink(email, "recovery");

  await page.goto(link);
  await expect(page.getByRole("heading", { name: "Choose a new password" })).toBeVisible();
  await page.setViewportSize({ width: 360, height: 800 });
  await noSidewaysScroll(page);
  await page.screenshot({ path: testInfo.outputPath("reset-phone.png"), fullPage: true });
  await page.getByLabel("New password").fill(fresh);
  await page.getByLabel("Type it again").fill("something-else-1");
  await page.getByRole("button", { name: "Save new password" }).click();
  await expect(page.getByRole("alert").filter({ hasText: "not the same" })).toBeVisible();
  await page.getByLabel("Type it again").fill(fresh);
  await page.getByRole("button", { name: "Save new password" }).click();
  await expect(page.getByRole("heading", { name: "Add your website" })).toBeVisible();

  // The link works once, the old password no longer works, and the new one does.
  await page.context().clearCookies();
  await page.goto(link);
  await expect(page.getByText(/This link has expired/)).toBeVisible();
  await page.goto("/login");
  await page.getByLabel("Work email").fill(email);
  await page.getByLabel("Password").fill(old);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByText("The email or the password is not right.")).toBeVisible();
  await signIn(page, email, fresh);
});

/** The code an authenticator app shows (RFC 6238: SHA-1, 30 seconds, 6 digits). */
function appCode(key: string, at = Date.now()): string {
  const bits = [...key]
    .map((letter) =>
      "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567".indexOf(letter).toString(2).padStart(5, "0"),
    )
    .join("");
  const secret = Buffer.from((bits.match(/.{8}/g) ?? []).map((byte) => parseInt(byte, 2)));
  const counter = Buffer.alloc(8);
  counter.writeBigUInt64BE(BigInt(Math.floor(at / 30_000)));
  const hash = createHmac("sha1", secret).update(counter).digest();
  const number = hash.readUInt32BE(hash[19]! & 15) & 0x7fffffff;
  return String(number % 1_000_000).padStart(6, "0");
}

test("two-factor sign-in: on, asked at sign-in and at a reset, and off", async ({
  page,
  browser,
}, testInfo) => {
  test.setTimeout(120_000);
  const email = `e2e-two-factor-${Date.now()}@example.test`;
  const [password, fresh] = [`local-${crypto.randomUUID()}`, `local-${crypto.randomUUID()}`];
  await signUp(page, email, password);
  await page.goto(await confirmationLink(email));
  await expect(page.getByRole("heading", { name: "Add your website" })).toBeVisible();

  // Another device, signed in before it is turned on.
  const phone = await (await browser.newContext()).newPage();
  const signIn = async (on: typeof page, secret: string) => {
    await on.goto("/login");
    await on.getByLabel("Work email").fill(email);
    await on.getByLabel("Password").fill(secret);
    await on.getByRole("button", { name: "Sign in", exact: true }).click();
  };
  await signIn(phone, password);
  await expect(phone.getByRole("heading", { name: "Add your website" })).toBeVisible();

  await page.goto("/settings?tab=security");
  await page.getByRole("button", { name: "Turn on two-factor sign-in" }).click();
  await expect(page.getByRole("img", { name: /QR code/ })).toBeVisible();
  await page.setViewportSize({ width: 360, height: 800 });
  await noSidewaysScroll(page);
  await page.screenshot({ path: testInfo.outputPath("two-factor-phone.png"), fullPage: true });
  const key = (await page.locator("form code").textContent()) ?? "";
  await page.getByLabel(/Type the 6 digits/).fill("000000");
  await page.getByRole("button", { name: "Turn on", exact: true }).click();
  await expect(page.getByText("This code is not right")).toBeVisible();
  await page.getByLabel(/Type the 6 digits/).fill(appCode(key));
  await page.getByRole("button", { name: "Turn on", exact: true }).click();
  await expect(page.getByText("Two-factor sign-in is on.")).toBeVisible();
  await phone.goto("/dashboard");
  await expect(phone.getByText("Your session has ended")).toBeVisible();

  // The password alone opens no page.
  await signIn(phone, password);
  await expect(phone.getByRole("heading", { name: "Enter your code" })).toBeVisible();
  for (const path of ["/dashboard", "/settings", "/setup"]) {
    await phone.goto(path);
    await expect(phone).toHaveURL(/\/login\/code$/);
  }
  await phone.setViewportSize({ width: 360, height: 800 });
  await noSidewaysScroll(phone);
  await phone.screenshot({ path: testInfo.outputPath("code-phone.png"), fullPage: true });
  await phone.getByLabel("Code").fill(appCode(key));
  await phone.getByRole("button", { name: "Continue" }).click();
  await expect(phone.getByRole("heading", { name: "Add your website" })).toBeVisible();

  // Neither does the link in a reset email.
  await phone.context().clearCookies();
  await phone.goto("/forgot-password");
  await phone.getByLabel("Work email").fill(email);
  await phone.getByRole("button", { name: "Send reset link" }).click();
  // The answer sets the cookie that the link needs, and the email can arrive before it.
  await expect(phone.getByRole("heading", { name: "Check your email" })).toBeVisible();
  await phone.goto(await mailLink(email, "recovery"));
  await expect(phone.getByRole("heading", { name: "Enter your code" })).toBeVisible();
  await phone.getByLabel("Code").fill(appCode(key));
  await phone.getByRole("button", { name: "Continue" }).click();
  await phone.getByLabel("New password").fill(fresh);
  await phone.getByLabel("Type it again").fill(fresh);
  await phone.getByRole("button", { name: "Save new password" }).click();
  await expect(phone.getByRole("heading", { name: "Add your website" })).toBeVisible();

  await phone.goto("/settings?tab=security");
  await phone.getByRole("button", { name: "Turn off two-factor sign-in" }).click();
  await phone.getByLabel(/To turn it off/).fill(appCode(key));
  await phone.getByRole("button", { name: "Turn off", exact: true }).click();
  await expect(phone.getByText("Two-factor sign-in is off.")).toBeVisible();
  await phone.context().clearCookies();
  await signIn(phone, fresh);
  await expect(phone.getByRole("heading", { name: "Add your website" })).toBeVisible();
  await phone.context().close();
});
