import { expect, test } from "@playwright/test";

for (const { name, colorScheme, width } of [
  { name: "light", colorScheme: "light", width: 1280 },
  { name: "dark", colorScheme: "dark", width: 1280 },
  { name: "phone", colorScheme: "light", width: 360 },
] as const) {
  test(`the web app reaches every service (${name})`, async ({ browser, baseURL }, testInfo) => {
    const context = await browser.newContext({
      baseURL,
      colorScheme,
      viewport: { width, height: 720 },
    });
    const page = await context.newPage();
    await page.goto("/status");

    const services = page.getByRole("list", { name: "Service status" }).getByRole("listitem");
    await expect(services).toHaveText([
      /API\s*Connected/,
      /Database\s*Connected/,
      /Job queue\s*Connected/,
    ]);
    const background = await page.evaluate(() => getComputedStyle(document.body).backgroundColor);
    expect(background).toBe(colorScheme === "dark" ? "rgb(7, 34, 42)" : "rgb(220, 239, 236)");
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    expect(overflow).toBeLessThanOrEqual(0);

    await page.screenshot({ path: testInfo.outputPath(`${name}.png`) });
    await context.close();
  });
}
