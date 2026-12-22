import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

const calls = vi.hoisted(() => ({ tokens: [] as string[], result: "weekly_email" as string }));

vi.mock("@/lib/api", () => ({
  unsubscribe: async (token: string) => {
    calls.tokens.push(token);
    return calls.result;
  },
}));
vi.mock("@/app/(public)/unsubscribe/actions", () => ({ confirmUnsubscribe: vi.fn() }));

import { POST } from "@/app/(public)/unsubscribe/one-click/route";
import UnsubscribePage from "@/app/(public)/unsubscribe/page";

afterEach(cleanup);
beforeEach(() => {
  calls.tokens = [];
  calls.result = "weekly_email";
});

const page = async (query: Record<string, string>) =>
  render(await UnsubscribePage({ searchParams: Promise.resolve(query) } as never));

test("opening the link changes nothing: it asks to confirm (mail scanners open links)", async () => {
  await page({ token: "u1.abc.weekly_email.sig" });
  expect(screen.getByRole("heading", { level: 1 }).textContent).toBe(
    "Unsubscribe from Kyro emails",
  );
  expect(screen.getByRole("button", { name: "Unsubscribe" })).toBeTruthy();
  expect(calls.tokens).toEqual([]);
});

test("the result says what stopped and that billing emails still arrive", async () => {
  await page({ result: "weekly_email" });
  expect(screen.getByRole("status").textContent).toMatch(/not send you the weekly email again/);
  expect(screen.getByRole("status").textContent).toMatch(/Billing emails/);
});

test("a missing token or an unknown result reads as an invalid link", async () => {
  await page({});
  expect(screen.getByRole("alert").textContent).toMatch(/not valid|cut short/);
  cleanup();
  await page({ result: "constructor" });
  expect(screen.getByRole("heading", { level: 1 }).textContent).toBe(
    "This unsubscribe link is not valid",
  );
});

const oneClick = (query: string) =>
  POST(
    new Request(`http://localhost:3000/unsubscribe/one-click${query}`, {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: "List-Unsubscribe=One-Click",
    }),
  );

test("RFC 8058 one-click POST unsubscribes with the token from the address", async () => {
  const response = await oneClick("?token=u1.abc.all.sig");
  expect(response.status).toBe(200);
  expect(calls.tokens).toEqual(["u1.abc.all.sig"]);
});

test("one-click refuses a missing or forged token, and says so when the API is down", async () => {
  expect((await oneClick("")).status).toBe(400);
  const noBody = await POST(
    new Request("http://localhost:3000/unsubscribe/one-click?token=u1.abc.all.sig", {
      method: "POST",
    }),
  );
  expect(noBody.status).toBe(400);
  expect(calls.tokens).toEqual([]);
  calls.result = "invalid";
  expect((await oneClick("?token=forged")).status).toBe(400);
  calls.result = "failed";
  expect((await oneClick("?token=u1.abc.all.sig")).status).toBe(503);
});
