import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

const auth = vi.hoisted(() => ({
  signUp: vi.fn(),
  resetPasswordForEmail: vi.fn(),
  getUser: vi.fn(),
  updateUser: vi.fn(),
  signOut: vi.fn(),
  signInWithOAuth: vi.fn(),
}));
vi.mock("@/lib/session", () => ({ sessionClient: async () => ({ auth }) }));
vi.mock("next/navigation", () => ({
  redirect: (url: string) => {
    throw new Error(`redirect:${url}`);
  },
}));

import { continueWith, requestReset, resetPassword, signUp } from "@/app/(auth)/actions";
import { AuthForm } from "@/app/(auth)/auth-form";
import { ForgotForm } from "@/app/(auth)/password-forms";
import { WebsiteForm } from "@/app/setup/forms";
import { TERMS_VERSION } from "@/lib/terms";
import { checkHuman, humanCheckOff, isLocal, turnstileKeys } from "@/lib/turnstile";

const cloudflare = vi.fn();
const answer = (body: unknown) => ({ json: async () => body });

beforeEach(() => {
  for (const mock of Object.values(auth)) mock.mockReset().mockResolvedValue({ error: null });
  auth.getUser.mockResolvedValue({ data: { user: { id: "u" } } });
  cloudflare.mockReset().mockResolvedValue(answer({ success: true }));
  vi.stubGlobal("fetch", cloudflare);
  vi.stubEnv("SITE_URL", "http://localhost:3000");
  vi.stubEnv("VERCEL", "");
  vi.stubEnv("HUMAN_CHECK_ENABLED", "true");
  vi.stubEnv("TURNSTILE_SITE_KEY", "");
  vi.stubEnv("TURNSTILE_SECRET_KEY", "");
  vi.spyOn(console, "error").mockImplementation(() => {});
});
afterEach(() => {
  cleanup();
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const form = (values: Record<string, string>) => {
  const data = new FormData();
  for (const [name, value] of Object.entries(values)) data.set(name, value);
  return data;
};
const GOOD = {
  full_name: "Ayesha Khan",
  email: "ayesha@example.test",
  password: "ten-or-more-1",
  terms: "on",
  human_proof: "a-token",
};

// The keys ----------------------------------------------------------------------------------

test("only this computer counts as local", () => {
  expect(isLocal({})).toBe(false);
  expect(isLocal({ NODE_ENV: "production" })).toBe(false);
  expect(isLocal({ NODE_ENV: "development" })).toBe(true);
  expect(isLocal({ NODE_ENV: "development", SITE_URL: "https://kyro.example" })).toBe(false);
  expect(isLocal({ SITE_URL: "http://127.0.0.1:3000" })).toBe(true);
  expect(isLocal({ VERCEL: "1" })).toBe(false);
  expect(isLocal({ VERCEL: "1", SITE_URL: "http://localhost:3000" })).toBe(false);
  expect(isLocal({ SITE_URL: "https://kyro.example" })).toBe(false);
  expect(isLocal({ SITE_URL: "http://localhost.evil.example" })).toBe(false);
  expect(isLocal({ SITE_URL: "not an address" })).toBe(false);
});

test("a hosted server never falls back to the test keys", () => {
  const hosted = { SITE_URL: "https://kyro.example" };
  const real = { TURNSTILE_SITE_KEY: "0xSITE", TURNSTILE_SECRET_KEY: "0xSECRET" };
  expect(turnstileKeys({ ...hosted })).toBeNull();
  expect(turnstileKeys({ ...hosted, TURNSTILE_SITE_KEY: "0xSITE" })).toBeNull();
  expect(turnstileKeys({ ...hosted, TURNSTILE_SECRET_KEY: "0xSECRET" })).toBeNull();
  for (const secret of [
    "1x0000000000000000000000000000000AA",
    "2x0000000000000000000000000000000AA",
    "3x0000000000000000000000000000000AA",
  ])
    expect(turnstileKeys({ ...hosted, ...real, TURNSTILE_SECRET_KEY: secret })).toBeNull();
  expect(
    turnstileKeys({ ...hosted, ...real, TURNSTILE_SITE_KEY: "1x00000000000000000000AA" }),
  ).toBeNull();
  expect(turnstileKeys({ ...hosted, ...real })).toEqual({ site: "0xSITE", secret: "0xSECRET" });
  expect(turnstileKeys({ NODE_ENV: "production" })).toBeNull();
  expect(turnstileKeys({ SITE_URL: "http://localhost:3000" })?.site).toBe(
    "1x00000000000000000000AA",
  );
});

test("only a clear yes from Cloudflare passes", async () => {
  expect(await checkHuman("t")).toBe("ok");
  for (const body of [{ success: false }, { success: "true" }, {}, null]) {
    cloudflare.mockResolvedValue(answer(body));
    expect(await checkHuman("t")).toBe("failed");
  }
  cloudflare.mockRejectedValue(new Error("down"));
  expect(await checkHuman("t")).toBe("unavailable");
  cloudflare.mockClear();
  expect(await checkHuman("")).toBe("failed");
  expect(await checkHuman("x".repeat(2049))).toBe("failed");
  expect(cloudflare).not.toHaveBeenCalled();
});

// Signing up --------------------------------------------------------------------------------

test("the name and the accepted terms go with the new account", async () => {
  expect(await signUp({}, form(GOOD))).toEqual({ sentTo: GOOD.email });
  expect(auth.signUp.mock.calls[0]?.[0]).toMatchObject({
    email: GOOD.email,
    options: { data: { full_name: "Ayesha Khan", terms_version: TERMS_VERSION } },
  });
});

test("no account without a name, the terms, or a person", async () => {
  for (const missing of ["full_name", "terms", "human_proof"]) {
    const state = await signUp({}, form({ ...GOOD, [missing]: "" }));
    expect(state.error).toBeTruthy();
    expect(state.sentTo).toBeUndefined();
  }
  cloudflare.mockResolvedValue(answer({ success: false }));
  expect((await signUp({}, form(GOOD))).error).toMatch(/person/);
  expect(auth.signUp).not.toHaveBeenCalled();
});

test("a hosted server without keys takes no new account", async () => {
  vi.stubEnv("SITE_URL", "https://kyro.example");
  expect((await signUp({}, form(GOOD))).error).toMatch(/not open/);
  expect(cloudflare).not.toHaveBeenCalled();
  expect(auth.signUp).not.toHaveBeenCalled();
});

test("the check is off on a hosted server until the team turns it on (D-133)", async () => {
  const hosted = { SITE_URL: "https://kyro.example" };
  expect(humanCheckOff(hosted)).toBe(true);
  expect(humanCheckOff({ ...hosted, HUMAN_CHECK_ENABLED: "true" })).toBe(false);
  expect(humanCheckOff({ SITE_URL: "http://localhost:3000" })).toBe(false);
  vi.stubEnv("SITE_URL", hosted.SITE_URL);
  vi.stubEnv("HUMAN_CHECK_ENABLED", "");
  expect(await signUp({}, form({ ...GOOD, human_proof: "" }))).toEqual({ sentTo: GOOD.email });
  expect(cloudflare).not.toHaveBeenCalled();
  render(<AuthForm mode="signup" siteKey={null} unchecked />);
  expect(screen.queryByRole("status")).toBeNull();
  expect(screen.getByRole("button", { name: "Create account" })).toHaveProperty("disabled", false);
});

test("a known address gets the same answer", async () => {
  auth.signUp.mockResolvedValue({ error: { code: "user_already_exists", status: 422 } });
  expect(await signUp({}, form(GOOD))).toEqual({ sentTo: GOOD.email });
});

test("the form waits for the check, and says when sign-up is closed", () => {
  render(<AuthForm mode="signup" siteKey={null} />);
  expect(screen.getByRole("status").textContent).toMatch(/not open right now/);
  expect(screen.getByRole("button", { name: "Create account" })).toHaveProperty("disabled", true);
  cleanup();
  render(<AuthForm mode="login" />);
  expect(screen.getByRole("button", { name: "Sign in" })).toHaveProperty("disabled", false);
  expect(screen.getByRole("link", { name: "Forgot password?" }).getAttribute("href")).toBe(
    "/forgot-password",
  );
});

// Password reset ----------------------------------------------------------------------------

test("the reset never says whether an account exists", async () => {
  const known = await requestReset({}, form({ email: "a@example.test" }));
  // Every error of the sending itself, which happens only for an address with an account.
  for (const error of [
    { code: "over_email_send_rate_limit", status: 429 },
    { code: "email_address_not_authorized", status: 400 },
    { code: "unexpected_failure", status: 500 },
    { code: "request_timeout", status: 504 },
  ]) {
    auth.resetPasswordForEmail.mockResolvedValue({ error });
    expect(await requestReset({}, form({ email: "a@example.test" }))).toEqual(known);
  }
  expect(known).toEqual({ sentTo: "a@example.test" });
  auth.resetPasswordForEmail.mockResolvedValue({
    error: { code: "over_request_rate_limit", status: 429 },
  });
  expect((await requestReset({}, form({ email: "a@example.test" }))).error).toMatch(/Too many/);
  auth.resetPasswordForEmail.mockResolvedValue({ error: { status: 0 } });
  expect((await requestReset({}, form({ email: "a@example.test" }))).error).toMatch(/not avail/);
});

test("setup asks for a person only when it must, and says when free scans are closed", () => {
  render(<WebsiteForm countries={[]} siteKey={null} />); // A paid plan.
  expect(screen.getByRole("button", { name: "Analyze" })).toHaveProperty("disabled", false);
  cleanup();
  render(<WebsiteForm countries={[]} siteKey={null} closed />);
  expect(screen.getByRole("status").textContent).toMatch(/not open right now/);
  expect(screen.getByRole("button", { name: "Analyze" })).toHaveProperty("disabled", true);
  cleanup();
  render(<WebsiteForm countries={[]} siteKey="1x00000000000000000000AA" askTerms />);
  expect(screen.getByRole("button", { name: "Analyze" })).toHaveProperty("disabled", true);
  expect(screen.getByRole("status").textContent).toMatch(/Checking/);
  expect(screen.getByRole("checkbox")).toHaveProperty("required", true);
});

test("the form shows the neutral answer", async () => {
  render(<ForgotForm expired />);
  expect(screen.getByRole("status").textContent).toMatch(/expired/);
  fireEvent.change(screen.getByLabelText("Work email"), { target: { value: "a@example.test" } });
  fireEvent.click(screen.getByRole("button", { name: "Send reset link" }));
  await waitFor(() => expect(screen.getByRole("status").textContent).toMatch(/^If a@example.test/));
});

test("a new password needs the session from the link, and ends the others", async () => {
  const typed = { password: "a-new-password-1", confirm: "a-new-password-1" };
  expect((await resetPassword({}, form({ ...typed, confirm: "x" }))).error).toMatch(/not the same/);
  expect((await resetPassword({}, form({ password: "short", confirm: "short" }))).error).toMatch(
    /10 or more/,
  );
  const urdu = "پ".repeat(37); // 74 bytes.
  expect((await resetPassword({}, form({ password: urdu, confirm: urdu }))).error).toMatch(
    /too long/,
  );
  auth.getUser.mockResolvedValueOnce({ data: { user: null }, error: { status: 0 } });
  expect((await resetPassword({}, form(typed))).error).toMatch(/not available/);
  auth.getUser.mockResolvedValueOnce({ data: { user: null } });
  await expect(resetPassword({}, form(typed))).rejects.toThrow("/forgot-password?notice=link");
  expect(auth.updateUser).not.toHaveBeenCalled();

  auth.updateUser.mockResolvedValueOnce({ error: { code: "same_password", status: 422 } });
  expect((await resetPassword({}, form(typed))).error).toMatch(/not used/);
  expect(auth.signOut).not.toHaveBeenCalled();

  await expect(resetPassword({}, form(typed))).rejects.toThrow("redirect:/dashboard");
  expect(auth.signOut).toHaveBeenCalledWith({ scope: "others" });
});

// Google and GitHub ---------------------------------------------------------------------------

test("both pages offer Google and GitHub, also while they are off", () => {
  for (const mode of ["login", "signup"] as const) {
    render(<AuthForm mode={mode} siteKey="k" />);
    expect(screen.getByRole("button", { name: "Continue with Google" })).toBeDefined();
    expect(screen.getByRole("button", { name: "Continue with GitHub" })).toBeDefined();
    cleanup();
  }
});

test("a sign-in that is off says so instead of opening an error page", async () => {
  cloudflare.mockResolvedValue({
    ok: true,
    json: async () => ({ external: { google: false, github: true } }),
  });
  auth.signInWithOAuth.mockResolvedValue({
    data: { url: "https://github.com/login" },
    error: null,
  });
  await expect(continueWith(form({ provider: "google" }))).rejects.toThrow(
    "redirect:/login?notice=google-off",
  );
  expect(auth.signInWithOAuth).not.toHaveBeenCalled();
  await expect(continueWith(form({ provider: "github" }))).rejects.toThrow(
    "redirect:https://github.com/login",
  );
  await expect(continueWith(form({ provider: "azure" }))).rejects.toThrow(
    "redirect:/login?notice=oauth",
  );
  render(<AuthForm mode="login" notice="google-off" />);
  expect(screen.getByRole("status").textContent).toMatch(/Google sign-in is not switched on yet/);
});

test.each(["login", "signup"] as const)("the password can be shown and hidden (%s)", (mode) => {
  render(<AuthForm mode={mode} siteKey={null} unchecked />);
  const field = screen.getByLabelText("Password") as HTMLInputElement;
  fireEvent.change(field, { target: { value: "ten-or-more-1" } });
  expect(field.type).toBe("password");
  fireEvent.click(screen.getByRole("button", { name: "Show password" }));
  expect(field.type).toBe("text");
  expect(field.value).toBe("ten-or-more-1");
  fireEvent.click(screen.getByRole("button", { name: "Hide password" }));
  expect(field.type).toBe("password");
});
