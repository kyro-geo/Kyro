import "server-only";

import { redirect } from "next/navigation";

import { api, type Brand } from "./api";
import type { Currency } from "./pricing";

/** After the payment page: a new account that has paid goes on to setup, others to their plan. */
export async function afterPayment(
  notice: string,
  currency: Currency,
  planPaid = false,
): Promise<never> {
  if (planPaid) {
    const brands = await api<Brand[]>("GET", "/brands");
    if (brands.ok && brands.data.length === 0) redirect("/setup?notice=plan-paid");
  }
  redirect(`/settings?tab=billing&currency=${currency}&notice=${notice}`);
}
