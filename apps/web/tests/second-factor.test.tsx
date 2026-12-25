import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

const mfa = vi.hoisted(() => ({
  getAuthenticatorAssuranceLevel: vi.fn(),
  challengeAndVerify: vi.fn(),
  listFactors: vi.fn(),
  enroll: vi.fn(),
  unenroll: vi.fn(),
}));
const auth = vi.hoisted(() => ({ getUser: vi.fn(), updateUser: vi.fn(), signOut: vi.fn() }));
const api = vi.hoisted(() => vi.fn());
vi.mock("@/lib/session", () => ({ sessionClient: async () => ({ auth: { ...auth, mfa } }) }));
vi.mock("@/lib/api", () => ({ api }));
vi.mock("next/cache", () => ({ revalidatePath: vi.fn() }));
vi.mock("next/navigation", () => ({
  redirect: (url: string) => {
    throw new Error(`redirect:${url}`);
  },
}));

import { enterCode, resetPassword } from "@/app/(auth)/actions";
import CodePage from "@/app/(auth)/login/code/page";
import ResetPasswordPage from "@/app/(auth)/reset-password/page";
import { confirmTwoFactor, startTwoFactor, turnOffTwoFactor } from "@/app/settings/actions";
import { TwoFactor } from "@/app/settings/two-factor";

const factor = (status: string, id = "f1") => ({ id, status, factor_type: "totp" });
const signedIn = (factors: unknown[], level = "aal1") => {
  auth.getUser.mockResolvedValue({ data: { user: { id: "u", factors } } });
  mfa.getAuthenticatorAssuranceLevel.mockResolvedValue({ data: { currentLevel: level } });
};
const form = (values: Record<string, string>) => {
  const data = new FormData();
  for (const [name, value] of Object.entries(values)) data.set(name, value);
  return data;
};
const query = (next?: string) =>
  ({ params: Promise.resolve({}), searchParams: Promise.resolve(next ? { next } : {}) }) as never;

beforeEach(() => {
  for (const mock of [...Object.values(mfa), ...Object.values(auth)])
    mock.mockReset().mockResolvedValue({ data: {}, error: null });
  api.mockReset().mockResolvedValue({ ok: true });
  signedIn([factor("verified")]);
});
afterEach(cleanup);

test("the right code finishes the sign-in, or goes on to the new password", async () => {
  await expect(enterCode({}, form({ code: "123 456" }))).rejects.toThrow("redirect:/dashboard");
  expect(mfa.challengeAndVerify).toHaveBeenCalledWith({ factorId: "f1", code: "123456" });
  await expect(enterCode({}, form({ code: "123456", next: "reset" }))).rejects.toThrow(
    "redirect:/reset-password",
  );
  // Only the one known place, never an address from the form.
  await expect(
    enterCode({}, form({ code: "123456", next: "https://evil.example" })),
  ).rejects.toThrow("redirect:/dashboard");
});

test("a try is counted before the code is checked, and none is left after ten", async () => {
  mfa.challengeAndVerify.mockImplementation(async () => {
    expect(api).toHaveBeenCalledWith("POST", "/account/second-factor/attempts");
    return { error: { code: "mfa_verification_failed", status: 422 } };
  });
  expect((await enterCode({}, form({ code: "123456" }))).error).toMatch(/not right/);
  mfa.challengeAndVerify.mockClear();
  api.mockResolvedValue({ ok: false, status: 429, problem: { message: "Too many codes." } });
  expect((await enterCode({}, form({ code: "123456" }))).error).toBe("Too many codes.");
  expect(mfa.challengeAndVerify).not.toHaveBeenCalled();
  api.mockClear();
  for (const code of ["", "12345", "1234567", "abcdef"])
    expect((await enterCode({}, form({ code }))).error).toMatch(/6 digits/);
  expect(api).not.toHaveBeenCalled();
});

test("the code page is only for a session that owes a code", async () => {
  render(await CodePage(query()));
  expect(screen.getByRole("heading", { name: "Enter your code" })).toBeTruthy();
  signedIn([factor("verified")], "aal2");
  await expect(CodePage(query())).rejects.toThrow("redirect:/dashboard");
  signedIn([factor("unverified")]);
  await expect(CodePage(query("reset"))).rejects.toThrow("redirect:/reset-password");
  auth.getUser.mockResolvedValue({ data: { user: null } });
  await expect(CodePage(query())).rejects.toThrow("redirect:/login");
});

test("another kind of factor, or no answer, never loops or signs in", async () => {
  signedIn([{ id: "f2", status: "verified", factor_type: "phone" }]);
  render(await CodePage(query()));
  expect((await enterCode({}, form({ code: "123456" }))).error).toMatch(/needs help/);
  expect(mfa.challengeAndVerify).not.toHaveBeenCalled();
  auth.getUser.mockResolvedValue({ data: { user: null }, error: { status: 0 } });
  await expect(CodePage(query())).rejects.toThrow("unavailable");
});

test("a reset link alone cannot change the password", async () => {
  await expect(ResetPasswordPage()).rejects.toThrow("redirect:/login/code?next=reset");
  auth.updateUser.mockResolvedValue({ error: { code: "insufficient_aal", status: 403 } });
  const typed = { password: "a-new-password-1", confirm: "a-new-password-1" };
  await expect(resetPassword({}, form(typed))).rejects.toThrow("redirect:/login/code?next=reset");
  signedIn([factor("verified")], "aal2");
  render(await ResetPasswordPage());
  expect(screen.getByRole("heading", { name: "Choose a new password" })).toBeTruthy();
});

test("setting it up shows a key, clears an unfinished try, and needs a code", async () => {
  mfa.listFactors.mockResolvedValue({
    data: { all: [factor("unverified", "old"), factor("verified", "kept")] },
    error: null,
  });
  mfa.enroll.mockResolvedValue({
    data: {
      id: "new",
      totp: { secret: "KEY234", qr_code: 'data:image/svg+xml;utf-8,<svg fill="#000"/>' },
    },
    error: null,
  });
  const setup = await startTwoFactor();
  expect(mfa.unenroll.mock.calls).toEqual([[{ factorId: "old" }]]);
  expect(setup).toMatchObject({ factor: "new", secret: "KEY234" });
  expect(atob(setup.qr!.split(",")[1]!)).toBe('<svg fill="#000"/>');

  render(<TwoFactor on={false} />);
  fireEvent.click(screen.getByRole("button", { name: "Turn on two-factor sign-in" }));
  await waitFor(() => expect(screen.getByText("KEY234")).toBeTruthy());
  expect(screen.getByRole("img").getAttribute("src")).toMatch(/^data:image\/svg\+xml;base64,/);

  mfa.challengeAndVerify.mockResolvedValueOnce({ error: { code: "mfa_verification_failed" } });
  const typed = form({ factor: "new", code: "123456" });
  expect((await confirmTwoFactor({}, typed)).error).toMatch(/not right/);
  await expect(confirmTwoFactor({}, typed)).rejects.toThrow("notice=two-factor-on");
});

test("turning it off needs a code too", async () => {
  mfa.challengeAndVerify.mockResolvedValueOnce({ error: { code: "mfa_verification_failed" } });
  expect((await turnOffTwoFactor({}, form({ code: "123456" }))).error).toMatch(/not right/);
  expect(mfa.unenroll).not.toHaveBeenCalled();
  await expect(turnOffTwoFactor({}, form({ code: "123456" }))).rejects.toThrow(
    "notice=two-factor-off",
  );
  expect(mfa.unenroll).toHaveBeenCalledWith({ factorId: "f1" });
});
