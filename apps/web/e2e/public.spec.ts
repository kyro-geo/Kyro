import { expect, test } from "@playwright/test";

/** The public site (S-1, S-2, FR-9.1): every page works logged out, in both themes and at 360 px. */
const PAGES = [
  { path: "/terms", heading: "Terms of Service" },
  { path: "/privacy", heading: "Privacy Policy" },
  { path: "/refunds", heading: "Refund Policy" },
  { path: "/cookies", heading: "Cookie notice" },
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
    for (const { path, heading } of PAGES) {
      const response = await page.goto(path);
      expect(response?.status()).toBe(200);
      await expect(page.getByRole("heading", { level: 1, name: heading })).toBeVisible();
      await expect(page.getByRole("note")).toContainText("Draft: to be reviewed by the team.");
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
      expect(overflow, path).toBeLessThanOrEqual(0);
    }
    await page.screenshot({ path: testInfo.outputPath(`legal-${name}.png`), fullPage: true });
    await context.close();
  });
}

test("an unknown public route shows the friendly 404 page", async ({ page }) => {
  const response = await page.goto("/no-such-page");
  expect(response?.status()).toBe(404);
  await expect(page.getByRole("heading", { name: "Page not found" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Home" })).toBeVisible();
});

test("the site is not indexed before launch (D-082)", async ({ page }) => {
  await page.goto("/terms");
  await expect(page.locator('meta[name="robots"]')).toHaveAttribute("content", /noindex/);
});

test("the menu works at 360 px with the keyboard", async ({ browser, baseURL }) => {
  const context = await browser.newContext({ baseURL, viewport: { width: 360, height: 800 } });
  const page = await context.newPage();
  await page.goto("/terms");
  const menu = page.getByText("Menu", { exact: true });
  await menu.focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("link", { name: "Pricing" }).first()).toBeVisible();
  await context.close();
});
