import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";

import { faqs } from "@/app/(public)/faq";
import { PricingSection } from "@/app/(public)/pricing-section";
import { type Currency, money, type Period, priceOf } from "@/lib/pricing";
import { siteHint } from "@/lib/site-hint";

import { CATALOG } from "./catalog";

afterEach(cleanup);

const cards = () => within(screen.getByRole("list", { name: "Plans" })).getAllByRole("listitem");

// FT-105: every price on the page equals the configuration, for each currency and period.
test.each([
  ["USD", "month"],
  ["USD", "year"],
  ["PKR", "month"],
  ["PKR", "year"],
] as [Currency, Period][])("all prices equal the configuration (%s, %s)", (currency, period) => {
  render(<PricingSection catalog={CATALOG} currency={currency} period={period} path="/pricing" />);
  const shown = cards().filter(
    (card) => card.parentElement?.getAttribute("aria-label") === "Plans",
  );
  expect(shown).toHaveLength(4);
  for (const [i, plan] of CATALOG.plans.entries()) {
    const card = shown[i]!;
    expect(within(card).getByRole("heading").textContent).toBe(plan.name);
    const expected =
      plan.rank === 0
        ? money(0, currency)
        : `${money(priceOf(plan, currency, period)!.amount_minor, currency)} /${period}`;
    expect(card.textContent).toContain(expected);
  }
});

test("the toggles are links that keep the other choice", () => {
  render(<PricingSection catalog={CATALOG} currency="PKR" period="year" path="/" />);
  const usd = screen.getByRole("link", { name: "USD" });
  expect(usd.getAttribute("href")).toBe("/?currency=USD&period=year#pricing");
  expect(
    screen.getByRole("link", { name: /Yearly · 2 months free/ }).getAttribute("aria-current"),
  ).toBe("true");
});

test("the pricing page has the start and test-mode lines, the landing page does not", () => {
  render(<PricingSection catalog={CATALOG} currency="USD" period="month" path="/" />);
  expect(document.body.textContent).not.toMatch(
    /its payment is confirmed|Test mode|credits and add-ons/,
  );
  cleanup();
  render(<PricingSection catalog={CATALOG} currency="USD" period="month" path="/pricing" notes />);
  expect(screen.queryByText("Credits per action")).toBeNull();
  expect(document.body.textContent).toContain("Free needs no card and does not end.");
  expect(document.body.textContent).not.toMatch(/trial/i);
  expect(document.body.textContent).toContain("Test mode: no real payment is taken yet.");
});

test("live mode drops the test-mode line", () => {
  render(
    <PricingSection
      catalog={{ ...CATALOG, test_mode: false }}
      currency="USD"
      period="month"
      path="/pricing"
      notes
    />,
  );
  expect(document.body.textContent).not.toContain("Test mode");
});

test("without the configuration no price is shown", () => {
  render(<PricingSection catalog={null} currency="USD" period="month" path="/" />);
  expect(screen.getByRole("alert").textContent).toContain("Prices could not be loaded");
  expect(document.body.textContent).not.toMatch(/\$\d|Rs \d/);
});

test("the comparison table has a column per plan", () => {
  render(<PricingSection catalog={CATALOG} currency="USD" period="month" path="/" />);
  const table = screen.getByRole("table", { name: /All limits come from the plans configuration/ });
  expect(
    within(table)
      .getAllByRole("columnheader")
      .map((c) => c.getAttribute("aria-label")),
  ).toEqual(["Free", "Starter", "Pro", "Agency"]);
  expect(within(table).getByRole("row", { name: /^Brands/ }).textContent).toBe("Brands111Up to 5");
  // The button opens the rest of the rows (D-130).
  expect(within(table).queryByRole("row", { name: /^Page Builder/ })).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Compare all plan features" }));
  expect(within(table).getByRole("row", { name: /^Page Builder/ })).toBeTruthy();
});

test("the FAQ reads prices and Free's limits from the configuration", () => {
  const answers = faqs(CATALOG)
    .map((f) => f.a)
    .join(" ");
  expect(answers).toContain("Starter Rs 3,999, Pro Rs 9,999, Agency Rs 20,999 a month");
  expect(answers).toContain("up to 10 pages, 10 recommended questions measured once on Gemini");
  expect(
    faqs(null)
      .map((f) => f.a)
      .join(" "),
  ).not.toMatch(/Rs \d/);
});

test("only a plain host name is carried from the landing page to setup (FR-9.3)", () => {
  expect(siteHint("https://www.Example.pk/about?x=1")).toBe("example.pk");
  expect(siteHint("  zafar-co.com.pk ")).toBe("zafar-co.com.pk");
  expect(siteHint("javascript:alert(1)")).toBeUndefined();
  expect(siteHint("localhost")).toBeUndefined();
  expect(siteHint("a b.com")).toBeUndefined();
  expect(siteHint(["x.com"])).toBeUndefined();
  expect(siteHint("")).toBeUndefined();
});
