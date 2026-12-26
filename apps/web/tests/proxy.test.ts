import { NextRequest } from "next/server";
import { beforeEach, expect, test, vi } from "vitest";

const getSession = vi.hoisted(() => vi.fn());
vi.mock("@/lib/session", () => ({ authClient: () => ({ auth: { getSession } }) }));

import { proxy } from "@/proxy";

const ask = (path: string, method = "GET") =>
  proxy(new NextRequest(`http://localhost:3000${path}`, { method }));
beforeEach(() => getSession.mockResolvedValue({ data: { session: null } }));

test("a page without a login goes to the login page", async () => {
  const answer = await ask("/settings?tab=billing");
  expect(answer.status).toBe(307);
  expect(answer.headers.get("location")).toBe("http://localhost:3000/login");
});

test("a form without a login reaches its action, which knows how to answer", async () => {
  const answer = await ask("/settings", "POST");
  expect(answer.headers.get("location")).toBeNull();
});

test("the pages for a half-finished sign-in stay open, and a login passes", async () => {
  for (const path of ["/login/code", "/reset-password", "/start?plan=pro"])
    expect((await ask(path)).headers.get("location")).toBeNull();
  getSession.mockResolvedValue({ data: { session: {} } });
  expect((await ask("/dashboard")).headers.get("location")).toBeNull();
});
