import { expect, type Page } from "@playwright/test";

/** Shared by the browser tests. The mail catcher is the local one in Compose. */
const MAIL = "http://localhost:8025/api/v1";
export async function confirmationLink(email: string): Promise<string> {
  let link: string | undefined;
  await expect
    .poll(
      async () => {
        const found = await fetch(`${MAIL}/search?query=${encodeURIComponent(`to:${email}`)}`);
        const { messages } = (await found.json()) as { messages: { ID: string }[] };
        if (!messages[0]) return undefined;
        const message = await fetch(`${MAIL}/message/${messages[0].ID}`);
        const { Text } = (await message.json()) as { Text: string };
        link = /http:\/\/localhost:54321\/auth\/v1\/verify\S+?(?=[\s)]|$)/.exec(Text)?.[0];
        return link;
      },
      { timeout: 15_000 },
    )
    .toBeTruthy();
  return link!;
}

export async function signUp(page: Page, email: string, password: string) {
  await page.goto("/signup");
  await page.getByLabel("Full name").fill("Ayesha Khan");
  await page.getByLabel("Work email").fill(email);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("checkbox", { name: /I agree/ }).check();
  // The button waits for the human check: Cloudflare's test widget, which always passes.
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("heading", { name: "Check your email" })).toBeVisible();
}

export const noSidewaysScroll = async (page: Page) =>
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth - innerWidth),
  ).toBeLessThanOrEqual(0);

/** The newest link of one kind (`signup`, `email_change`) sent to an address. */
export async function mailLink(email: string, kind: string): Promise<string> {
  let link: string | undefined;
  const pattern = new RegExp(
    `http://localhost:54321/auth/v1/verify\\S+?type=${kind}\\S*?(?=[\\s)]|$)`,
  );
  await expect
    .poll(
      async () => {
        const found = await fetch(`${MAIL}/search?query=${encodeURIComponent(`to:${email}`)}`);
        const { messages } = (await found.json()) as { messages: { ID: string }[] };
        for (const { ID } of messages) {
          const message = await fetch(`${MAIL}/message/${ID}`);
          const { Text } = (await message.json()) as { Text: string };
          link = pattern.exec(Text)?.[0];
          if (link) return link;
        }
        return undefined;
      },
      { timeout: 15_000 },
    )
    .toBeTruthy();
  return link!;
}
