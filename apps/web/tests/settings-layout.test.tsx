import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

const api = vi.hoisted(() => vi.fn());
const updateUser = vi.hoisted(() => vi.fn());
vi.mock("@/lib/api", () => ({ api }));
vi.mock("@/lib/session", () => ({ sessionClient: async () => ({ auth: { updateUser } }) }));
vi.mock("next/cache", () => ({ revalidatePath: vi.fn() }));
vi.mock("next/navigation", () => ({ redirect: vi.fn() }));
vi.mock("next/headers", () => ({ cookies: vi.fn() }));
vi.mock("@/app/(auth)/actions", () => ({ logOut: vi.fn() }));
vi.mock("@/app/brands/actions", () => ({ deleteBrand: vi.fn() }));

import { saveAlert, saveProfile } from "@/app/settings/actions";
import { OpenLine } from "@/app/settings/open-line";

const form = (values: Record<string, string>) => {
  const data = new FormData();
  for (const [name, value] of Object.entries(values)) data.set(name, value);
  return data;
};

afterEach(cleanup);
beforeEach(() => {
  vi.clearAllMocks();
  api.mockResolvedValue({ ok: true, data: {} });
  updateUser.mockResolvedValue({ error: null });
});

test("Save changes asks to confirm a new address, and leaves the same one alone", async () => {
  const same = { email: "a@example.test", email_now: "a@example.test" };
  expect((await saveProfile({}, form(same))).done).toBe("Profile saved.");
  expect(updateUser).not.toHaveBeenCalled();
  const moved = await saveProfile({}, form({ ...same, email: "b@example.test" }));
  expect(updateUser).toHaveBeenCalledTimes(1);
  expect(moved.done).toMatch(/^Profile saved\. We sent a link .* b@example\.test/);
  updateUser.mockResolvedValue({ error: { code: "email_exists" } });
  expect((await saveProfile({}, form({ ...same, email: "c@example.test" }))).error).toMatch(
    /belongs to another account/,
  );
});

test("the PDF report switch can be saved, and an unknown one cannot", async () => {
  expect((await saveAlert({}, form({ id: "pdf_report" }))).done).toBe("Saved.");
  expect(api).toHaveBeenCalledWith("PUT", "/account/notifications", { pdf_report: false });
  expect((await saveAlert({}, form({ id: "weekly_email" }))).error).toBeTruthy();
});

test("a row opens its form only when its button is pressed", () => {
  render(
    <OpenLine title="Delete account" detail="For good." label="Delete account" danger>
      <p>Type it to confirm</p>
    </OpenLine>,
  );
  expect(screen.queryByText("Type it to confirm")).toBeNull();
  const button = screen.getByRole("button", { name: "Delete account" });
  fireEvent.click(button);
  expect(button.getAttribute("aria-expanded")).toBe("true");
  expect(screen.getByText("Type it to confirm")).toBeTruthy();
});
