import { cleanup, render, screen } from "@testing-library/react";
import { NextRequest } from "next/server";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  auth: { signUp: vi.fn(), signInWithPassword: vi.fn(), exchangeCodeForSession: vi.fn() },
  token: vi.fn(),
  api: vi.fn(),
}));
vi.mock("@/lib/session", () => ({
  sessionClient: async () => ({ auth: mocks.auth }),
  accessToken: mocks.token,
}));
vi.mock("@/lib/api", () => ({ api: mocks.api }));
vi.mock("next/cache", () => ({ revalidatePath: vi.fn() }));
vi.mock("next/navigation", () => ({
  redirect: (url: string) => {
    throw new Error(`redirect:${url}`);
  },
}));

import { logIn, signUp } from "@/app/(auth)/actions";
import { AuthForm } from "@/app/(auth)/auth-form";
import { PricingSection } from "@/app/(public)/pricing-section";
import { GET as confirm } from "@/app/auth/confirm/route";
import { GET as stripeReturn } from "@/app/settings/stripe/route";
import { GET as start } from "@/app/start/route";
import { planChoice } from "@/lib/plan-choice";

import { CATALOG } from "./catalog";

const SITE = "http://localhost:3000";
const PRO = "plan=pro&period=year&currency=USD";
const ask = (path: string) => new NextRequest(`${SITE}${path}`);
const form = (values: Record<string, string>) => {
  const data = new FormData();
  for (const [name, value] of Object.entries(values)) data.set(name, value);
  return data;
};
const chosen = { plan: "pro", period: "year", currency: "USD" };

beforeEach(() => {
  vi.stubEnv("SITE_URL", "https://kyro.example"); // Hosted: no human check (D-133).
  vi.stubEnv("HUMAN_CHECK_ENABLED", "");
  for (const mock of Object.values(mocks.auth)) mock.mockReset().mockResolvedValue({ error: null });
  mocks.token.mockReset().mockResolvedValue("token");
  mocks.api.mockReset();
});
afterEach(() => {
  cleanup();
  vi.unstubAllEnvs();
});

test("only a plan that is paid at the start is a choice", () => {
  const read = (values: Record<string, string>) => planChoice((name) => values[name]);
  expect(read(chosen)).toEqual(chosen);
  expect(read({ ...chosen, plan: "starter" })).toEqual({ ...chosen, plan: "starter" });
  for (const plan of ["free", "gold", ""]) expect(read({ ...chosen, plan })).toBeUndefined();
});

test("each plan's button names the plan, the period and the currency", () => {
  render(<PricingSection catalog={CATALOG} currency="USD" period="year" path="/pricing" />);
  const link = screen.getAllByRole("link", { name: "Choose Pro" })[0];
  expect(link?.getAttribute("href")).toBe(`/start?${PRO}`);
});

test("without a login the choice goes to sign-up", async () => {
  mocks.token.mockResolvedValue(null);
  await expect(start(ask(`/start?${PRO}`))).rejects.toThrow(`redirect:/signup?${PRO}`);
  await expect(start(ask("/start?plan=free"))).rejects.toThrow(/^redirect:\/signup$/);
});

test("with a login a paid plan goes to its own payment page, and Free to setup", async () => {
  const url = "https://checkout.stripe.com/c/pay";
  mocks.api.mockResolvedValue({ ok: true, data: { url } });
  await expect(start(ask(`/start?${PRO}`))).rejects.toThrow(`redirect:${url}`);
  expect(mocks.api).toHaveBeenCalledWith("POST", "/billing/checkout", chosen);
  const starter = { ...chosen, plan: "starter" };
  await expect(start(ask(`/start?${new URLSearchParams(starter)}`))).rejects.toThrow(
    `redirect:${url}`,
  );
  expect(mocks.api).toHaveBeenLastCalledWith("POST", "/billing/checkout", starter);
  mocks.api.mockClear();
  await expect(start(ask("/start?plan=free"))).rejects.toThrow("redirect:/setup");
  expect(mocks.api).not.toHaveBeenCalled();
});

test("the choice survives sign-up, the emailed link and signing in", async () => {
  render(<AuthForm mode="signup" unchecked choice={planChoice((n) => chosen[n as "plan"])} />);
  expect(document.querySelector<HTMLInputElement>('form input[name="plan"]')?.value).toBe("pro");
  await signUp(
    {},
    form({
      ...chosen,
      full_name: "A",
      email: "a@example.test",
      password: "ten-or-more-1",
      terms: "on",
    }),
  );
  expect(mocks.auth.signUp.mock.calls[0]?.[0].options.emailRedirectTo).toBe(
    `https://kyro.example/auth/confirm?${PRO}`,
  );
  const to = async (path: string) => (await confirm(ask(path))).headers.get("location");
  expect(await to(`/auth/confirm?code=c&${PRO}`)).toBe(`https://kyro.example/start?${PRO}`);
  expect(await to("/auth/confirm?code=c")).toBe("https://kyro.example/setup");
  mocks.auth.exchangeCodeForSession.mockResolvedValue({ error: { code: "other_browser" } });
  expect(await to(`/auth/confirm?code=c&${PRO}`)).toBe(
    `https://kyro.example/login?notice=confirmed&${PRO}`,
  );
  await expect(logIn({}, form({ ...chosen, email: "a@example.test" }))).rejects.toThrow(
    `redirect:/start?${PRO}`,
  );
});

test("after paying, a new account goes to setup and others see their plan", async () => {
  let brands: unknown[] = [];
  let status = "paid";
  mocks.api.mockImplementation(async (_: string, path: string) =>
    path === "/brands" ? { ok: true, data: brands } : { ok: true, data: { status, kind: "plan" } },
  );
  const back = () => stripeReturn(ask("/settings/stripe?session=cs_test_1"));
  await expect(back()).rejects.toThrow("redirect:/setup?notice=plan-paid");
  brands = [{}];
  await expect(back()).rejects.toThrow("notice=checkout_done");
  status = "open";
  await expect(back()).rejects.toThrow("notice=stripe_open");
  mocks.api.mockResolvedValue({ ok: false });
  await expect(back()).rejects.toThrow("notice=stripe_unconfirmed");
});
