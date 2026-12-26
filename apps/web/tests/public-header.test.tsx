import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

const jar = vi.hoisted(() => ({ names: [] as string[] }));
vi.mock("next/headers", () => ({
  cookies: async () => ({ getAll: () => jar.names.map((name) => ({ name, value: "x" })) }),
  headers: async () => new Headers(),
}));
vi.mock("@/components/close-menus", () => ({ CloseMenus: () => null }));

import PublicLayout from "@/app/(public)/layout";

afterEach(cleanup);

async function header(...names: string[]) {
  jar.names = names;
  render(await PublicLayout({ children: null }));
  return [...screen.getByRole("navigation", { name: "Main" }).querySelectorAll("a")].map((a) =>
    a.getAttribute("href"),
  );
}

test("a visitor is offered sign-in, and the plans to get started", async () => {
  const links = await header("sb-abc-auth-token-code-verifier", "kyro_brand");
  expect(links).toContain("/login");
  expect(links.at(-1)).toBe("/login");
  expect(screen.getByRole("link", { name: "Get started" }).getAttribute("href")).toBe("/pricing");
  expect(links).not.toContain("/dashboard");
});

test.each(["sb-abc-auth-token", "sb-abc-auth-token.0"])(
  "a signed-in person is offered the dashboard, never sign-in (%s)",
  async (name) => {
    const links = await header(name);
    expect(links).toContain("/dashboard");
    expect(links).not.toContain("/login");
    expect(screen.queryByRole("link", { name: "Get started" })).toBeNull();
  },
);
