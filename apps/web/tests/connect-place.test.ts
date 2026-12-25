import { beforeEach, expect, test, vi } from "vitest";

const jar = vi.hoisted(() => new Map<string, string>());
const api = vi.hoisted(() => vi.fn());
vi.mock("server-only", () => ({}));
vi.mock("next/headers", () => ({
  cookies: async () => ({ set: (name: string, value: string) => jar.set(name, value) }),
}));
vi.mock("next/cache", () => ({ revalidatePath: () => {} }));
vi.mock("next/navigation", () => ({
  redirect: (url: string) => {
    throw new Error(url);
  },
}));
vi.mock("@/lib/api", () => ({ api }));
vi.mock("@/lib/session", () => ({ sessionClient: vi.fn() }));
vi.mock("@/app/(auth)/actions", () => ({ logOut: vi.fn() }));

import { NextRequest } from "next/server";

import { chooseGitHub, startGitHub, startGoogle } from "@/app/settings/actions";
import { GET as githubBack } from "@/app/settings/github/callback/route";
import { GET as googleBack } from "@/app/settings/google/callback/route";
import { CONNECT_COOKIE } from "@/lib/connections";

const form = (from?: string) => {
  const data = new FormData();
  data.set("brand", "b1");
  data.set("repository", "me/site");
  if (from) data.set("from", from);
  return data;
};
const back = (kind: string, query: string, from?: string) =>
  new NextRequest(`http://localhost:3000/settings/${kind}/callback?${query}`, {
    headers: from ? { cookie: `${CONNECT_COOKIE}=${from}` } : {},
  });

beforeEach(() => {
  jar.clear();
  api.mockReset();
});

test("a form returns to the page it was on, and never to another address", async () => {
  api.mockResolvedValue({ ok: true, data: {} });
  await expect(chooseGitHub(form("setup"))).rejects.toThrow(
    "/setup?step=connections&notice=github-chosen",
  );
  for (const from of [undefined, "settings", "https://evil.example"])
    await expect(chooseGitHub(form(from))).rejects.toThrow(
      /^\/settings\?tab=connections&notice=github-chosen$/,
    );
});

test("the way out to Google and GitHub remembers the page", async () => {
  api.mockResolvedValue({ ok: true, data: { url: "https://accounts.google.com/x" } });
  await expect(startGoogle(form("setup"))).rejects.toThrow("https://accounts.google.com/x");
  expect(jar.get(CONNECT_COOKIE)).toBe("setup");
  api.mockResolvedValue({ ok: true, data: { url: "https://github.com/apps/kyro/x" } });
  await expect(startGitHub(form("https://evil.example"))).rejects.toThrow("github.com/apps");
  expect(jar.get(CONNECT_COOKIE)).toBe("settings");
});

test("the way back leads to that page and forgets it", async () => {
  api.mockResolvedValue({ ok: true, data: { repository: "me/site" } });
  const query = `state=${"s".repeat(24)}&code=c&installation_id=7`;
  const done = await githubBack(back("github", query, "setup"));
  expect(done.headers.get("location")).toMatch(/\/setup\?step=connections&notice=github-chosen$/);
  expect(done.headers.get("set-cookie")).toContain(`${CONNECT_COOKIE}=;`);
  api.mockResolvedValue({ ok: true, data: { repository: null } });
  const choose = await githubBack(back("github", query));
  expect(choose.headers.get("location")).toMatch(
    /\/settings\?tab=connections&notice=github-connected$/,
  );
  const google = await googleBack(back("google", "error=access_denied&state=s", "setup"));
  expect(google.headers.get("location")).toMatch(/\/setup\?step=connections&notice=google-/);
});
