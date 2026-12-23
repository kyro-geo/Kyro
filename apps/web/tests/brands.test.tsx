import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { BrandSwitcher } from "@/components/brand-switcher";
import type { Brand, BrandOverview } from "@/lib/api";
import { chooseBrand } from "@/lib/brand";

const chosen = vi.hoisted(() => ({ value: undefined as string | undefined }));
vi.mock("next/headers", () => ({
  cookies: async () => ({
    get: (name: string) =>
      name === "kyro_brand" && chosen.value ? { value: chosen.value } : undefined,
  }),
}));
vi.mock("@/app/brands/actions", () => ({ switchBrand: vi.fn() }));

afterEach(cleanup);

const brand = { id: "a", name: "Zafar & Co.", domain: "zafar.example", city: "Lahore" } as Brand;
const line = (id: string, name: string, measured: boolean) => ({
  id,
  name,
  domain: `${id}.example`,
  status: "active" as const,
  returns_on_upgrade: false,
  questions: 10,
  competitors: 2,
  measured,
});
const overview = (used: number, limit: number | null): BrandOverview => ({
  brands: [line("a", "Zafar & Co.", true), line("b", "Clinic", false)].slice(0, used),
  brand_slots: { used, limit },
  questions: { used: 20, limit: 75 },
  credits_pooled: used > 1,
});

describe("chooseBrand", () => {
  it("keeps the chosen brand while the account still has it, else the first", async () => {
    const brands = [{ id: "a" }, { id: "b" }];
    chosen.value = "b";
    expect(await chooseBrand(brands)).toEqual({ id: "b" });
    chosen.value = "someone-elses";
    expect(await chooseBrand(brands)).toEqual({ id: "a" });
    chosen.value = undefined;
    expect(await chooseBrand([])).toBeUndefined();
  });
});

describe("BrandSwitcher", () => {
  it("lists the brands, the slots left and Manage brands on Agency", () => {
    render(<BrandSwitcher brand={brand} overview={overview(2, 5)} planName="Agency" />);
    expect(screen.getByText("Brands · 2 of 5")).toBeTruthy();
    expect(screen.getByText("First measurement in progress")).toBeTruthy();
    expect(screen.getByRole("link", { name: /\+ Add brand.*3 left on Agency/ })).toBeTruthy();
    expect(screen.getByRole("link", { name: "Manage brands" })).toBeTruthy();
  });

  it("locks Add brand on a one-brand plan, with the way to a bigger plan", () => {
    render(<BrandSwitcher brand={brand} overview={overview(1, 1)} planName="Pro" />);
    const locked = screen.getByRole("link", { name: /Add brand.*bigger plan/ });
    expect(locked.getAttribute("href")).toBe("/settings?tab=billing");
    expect(screen.queryByText("+ Add brand")).toBeNull();
  });

  it("says when every Agency brand is in use", () => {
    render(<BrandSwitcher brand={brand} overview={overview(2, 2)} planName="Agency" />);
    expect(screen.getByText("All 2 brands are in use. Delete one to add another.")).toBeTruthy();
  });
});
