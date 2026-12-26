import { type Currency, currencyOf, type Period, periodOf } from "./pricing";

/**
 * The paid plan a visitor chose on the public site (D-134), carried through sign-up, the
 * confirmation link and sign-in to the payment page. Free and Starter have nothing to pay at the
 * start (every account begins with the Starter trial), so they are no choice here: setup is next.
 */
const PAID_FIRST = ["pro", "agency"] as const;
export type PlanChoice = {
  plan: (typeof PAID_FIRST)[number];
  period: Period;
  currency: Currency;
};

/** Reads it from a page's address or a form. Only known values survive. */
export function planChoice(get: (name: string) => unknown): PlanChoice | undefined {
  const plan = PAID_FIRST.find((id) => id === get("plan"));
  return plan && { plan, period: periodOf(get("period")), currency: currencyOf(get("currency")) };
}

export const planQuery = (choice: { plan: string; period: Period; currency: Currency }) =>
  new URLSearchParams({
    plan: choice.plan,
    period: choice.period,
    currency: choice.currency,
  }).toString();

/** Where a signed-in person goes next: to pay for the chosen plan, or else to the usual page. */
export const startPath = (choice: PlanChoice | undefined, otherwise: string) =>
  choice ? `/start?${planQuery(choice)}` : otherwise;
