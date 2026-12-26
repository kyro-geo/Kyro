import type { NextRequest } from "next/server";

import { afterPayment } from "@/lib/after-payment";
import { api } from "@/lib/api";

const NOTICES: Record<string, string> = {
  paid: "safepay_paid",
  open: "safepay_open",
  failed: "safepay_failed",
};

/**
 * Safepay sends the customer back here with `?tracker=`. The address proves nothing: the API reads
 * the payment from Safepay itself, for the signed-in owner only, and applies it once (D-109).
 */
export async function GET(request: NextRequest): Promise<never> {
  const tracker = request.nextUrl.searchParams.get("tracker") ?? "";
  const reply = await api<{ status: string }>("POST", "/billing/safepay/confirm", { tracker });
  const notice = reply.ok
    ? (NOTICES[reply.data.status] ?? "safepay_review")
    : "safepay_unconfirmed";
  return afterPayment(notice, "PKR", notice === "safepay_paid");
}
