import type { NextRequest } from "next/server";

import { api } from "@/lib/api";
import { afterPayment } from "@/lib/after-payment";

/**
 * Stripe sends the customer back here with `?session=`. The address proves nothing: the API reads
 * the payment from Stripe itself, for the signed-in owner only, and applies it once (D-134).
 */
export async function GET(request: NextRequest): Promise<never> {
  const session = request.nextUrl.searchParams.get("session") ?? "";
  const reply = await api<{ status: string; kind: string }>("POST", "/billing/stripe/confirm", {
    session,
  });
  if (!reply.ok) return afterPayment("stripe_unconfirmed", "USD");
  if (reply.data.status !== "paid") return afterPayment("stripe_open", "USD");
  if (reply.data.kind === "top_up") return afterPayment("top_up_done", "USD");
  return afterPayment("checkout_done", "USD", true);
}
