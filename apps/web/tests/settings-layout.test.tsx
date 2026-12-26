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
import { BillingTab } from "@/app/settings/billing";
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

test("the upgrade button of a yearly plan stays yearly and shows its price", () => {
  const plan = (id: string, name: string, rank: number, month: number, year: number) => ({
    id,
    name,
    rank,
    engines: [],
    limits: { brands: 1 },
    features: {},
    prices: [
      { currency: "USD", period: "month", amount_minor: month },
      { currency: "USD", period: "year", amount_minor: year },
    ],
  });
  const props = {
    billing: {
      usd_open: true,
      pkr_open: false,
      test_mode: false,
      extra_questions: [],
      subscription: {
        plan_id: "starter",
        status: "active",
        provider: "stripe",
        currency: "USD",
        period: "year",
        current_period_end: "2027-06-01T00:00:00Z",
        cancel_at_period_end: false,
        scheduled_plan_id: null,
      },
      invoices: [],
    },
    catalog: {
      plans: [plan("starter", "Starter", 1, 1900, 19000), plan("pro", "Pro", 2, 4900, 49000)],
      add_ons: [],
      credit_costs: {},
    },
    rights: {
      plan: { id: "starter", name: "Starter", rank: 1 },
      source: "subscription",
      trial_ends_at: null,
      cycle_end: "2027-06-01T00:00:00Z",
    },
    brands: [],
    currency: "USD",
    // The switch on the page starts on Monthly.
    period: "month",
    downgrade: null,
    cancelling: false,
  } as unknown as Parameters<typeof BillingTab>[0];
  render(<BillingTab {...props} />);
  const button = screen.getByRole("button", { name: "Upgrade to Pro" }) as HTMLButtonElement;
  expect(new FormData(button.form!).get("period")).toBe("year");
  expect(screen.getByText(/\$490 a year\. Applies at once with a prorated charge\./)).toBeTruthy();
});
