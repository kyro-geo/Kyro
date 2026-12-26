import { expect, test } from "@playwright/test";

import { noSidewaysScroll } from "./helpers";

/** The public site (S-1, S-2, FR-9.1): every page works logged out, in both themes and at 360 px. */
const PAGES = [
  { path: "/", heading: "Know if AI recommends you", draft: false },
  { path: "/pricing", heading: "Start free. Pay when it earns its place.", draft: false },
  { path: "/docs", heading: "How Kyro works, and how to get the most from it", draft: false },
  { path: "/docs/cvi", heading: "Visibility score (CVI)", draft: false },
  { path: "/blog", heading: "Learn how AI search picks its answers", draft: false },
  {
    path: "/blog/how-to-read-an-ai-visibility-score-with",
    heading: "How to read an AI visibility score with confidence bands",
    draft: false,
  },
  { path: "/terms", heading: "Terms of Service" },
  { path: "/privacy", heading: "Privacy Policy" },
  { path: "/refunds", heading: "Refund Policy" },
  { path: "/cookies", heading: "Cookie notice" },
  { path: "/signup", heading: "Create your free account", draft: false },
  { path: "/login", heading: "Welcome back", draft: false },
  { path: "/forgot-password", heading: "Reset your password", draft: false },
];

for (const { name, colorScheme, width } of [
  { name: "light", colorScheme: "light", width: 1280 },
  { name: "dark", colorScheme: "dark", width: 1280 },
  { name: "phone", colorScheme: "light", width: 360 },
] as const) {
  test(`public pages open logged out (${name})`, async ({ browser, baseURL }, testInfo) => {
    const context = await browser.newContext({
      baseURL,
      colorScheme,
      viewport: { width, height: 800 },
    });
    const page = await context.newPage();
    for (const { path, heading, draft = true } of PAGES) {
      const response = await page.goto(path);
      expect(response?.status()).toBe(200);
      await expect(page.getByRole("heading", { level: 1, name: heading })).toBeVisible();
      if (draft)
        await expect(page.getByRole("note")).toContainText("Draft: to be reviewed by the team.");
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
      expect(overflow, path).toBeLessThanOrEqual(0);
    }
    await page.screenshot({ path: testInfo.outputPath(`legal-${name}.png`), fullPage: true });
    await page.goto("/");
    await page.screenshot({ path: testInfo.outputPath(`landing-${name}.png`), fullPage: true });
    await page.goto("/docs/cvi");
    await page.screenshot({ path: testInfo.outputPath(`docs-${name}.png`), fullPage: true });
    await page.goto("/blog");
    await page.screenshot({ path: testInfo.outputPath(`blog-${name}.png`), fullPage: true });
    await page.goto("/unsubscribe?token=u1.sample.weekly_email.sig");
    await page.screenshot({ path: testInfo.outputPath(`unsubscribe-${name}.png`), fullPage: true });
    // The human check is drawn, and the button opens once it passed (D-113).
    await page.goto("/signup");
    await expect(page.getByRole("button", { name: "Create account" })).toBeEnabled({
      timeout: 20_000,
    });
    await noSidewaysScroll(page);
    await page.screenshot({ path: testInfo.outputPath(`signup-${name}.png`), fullPage: true });
    await context.close();
  });
}

test("an unknown public route shows the friendly 404 page", async ({ page }) => {
  const response = await page.goto("/no-such-page");
  expect(response?.status()).toBe(404);
  await expect(page.getByRole("heading", { name: "Page not found" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Home" })).toBeVisible();
});

test("an unknown article or documentation page is the 404 page", async ({ page }) => {
  for (const path of ["/blog/no-such-article", "/docs/no-such-page"]) {
    const response = await page.goto(path);
    expect(response?.status(), path).toBe(404);
    await expect(page.getByRole("heading", { name: "Page not found" })).toBeVisible();
  }
});

test("documentation reads the weights from the API (FR-9.5)", async ({ page }) => {
  await page.goto("/docs/cvi");
  await expect(page.getByText(/% Measured: how often engines name you/)).toBeVisible();
  await expect(page.getByText("Kyro cannot guarantee rankings").first()).toBeVisible();
});

test("the site is not indexed before launch (D-082)", async ({ page }) => {
  await page.goto("/terms");
  await expect(page.locator('meta[name="robots"]')).toHaveAttribute("content", /noindex/);
});

test("the menu works at 360 px with the keyboard", async ({ browser, baseURL }) => {
  const context = await browser.newContext({ baseURL, viewport: { width: 360, height: 800 } });
  const page = await context.newPage();
  await page.goto("/terms");
  const menu = page.locator("summary", { hasText: "Menu" });
  await menu.focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("link", { name: "Pricing" }).first()).toBeVisible();
  await context.close();
});

test("the pricing toggles change every price to the configured one (FT-105)", async ({ page }) => {
  await page.goto("/pricing");
  const plans = page.locator("table", { hasText: "Starter" });
  await expect(plans).toContainText(/Rs 3,999\s*\/month/);
  await page.getByRole("link", { name: "USD" }).click();
  await expect(plans).toContainText(/\$19\s*\/month/);
  await expect(plans).toContainText(/\$49\s*\/month/);
  await page.getByRole("link", { name: /Yearly/ }).click();
  await expect(plans).toContainText(/\$190\s*\/year/);
  await expect(plans).toContainText(/\$990\s*\/year/);
  await expect(page.getByText("Test mode: no real payment is taken yet.")).toBeVisible();
});

test("the address box carries the address into sign-up (FR-9.3)", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Your website").first().fill("https://www.example.com/about");
  await page.getByRole("button", { name: "Check my business" }).first().click();
  await expect(page).toHaveURL(/\/signup\?site=/);
  await expect(page.getByText("setup starts with")).toContainText("example.com");
});

test("an unsubscribe link asks before it changes anything (D-083)", async ({ page }) => {
  await page.goto("/unsubscribe?token=u1.sample.weekly_email.sig");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Unsubscribe from Kyro emails");
  await expect(page.getByRole("button", { name: "Unsubscribe" })).toBeVisible();
  const robots = await page.locator('meta[name="robots"]').getAttribute("content");
  expect(robots).toContain("noindex");
  await page.goto("/unsubscribe");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(
    "This unsubscribe link is not valid",
  );
});

test("the one-click endpoint refuses a POST without a token", async ({ request }) => {
  const response = await request.post("/unsubscribe/one-click", {
    form: { "List-Unsubscribe": "One-Click" },
  });
  expect(response.status()).toBe(400);
});
