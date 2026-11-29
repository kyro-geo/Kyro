import { NextResponse } from "next/server";
import { accountUrl, admin, markPaid } from "@/lib/billing/server";
import { trackerPaid, verifyReturn } from "@/lib/billing/safepay";

/**
 * Safepay sends the browser back here after payment (form POST or GET). Always ends on the Account page.
 * Paid if the HMAC sig checks out, or, when Safepay sends no sig, if Safepay itself reports the tracker paid.
 */
async function handle(req: Request, p: URLSearchParams) {
  const orderId = p.get("order_id") ?? "";
  const { data: pay } = await admin().from("payments").select("provider_ref,amount,status")
    .eq("id", orderId).eq("provider", "safepay").maybeSingle();
  if (!pay) return NextResponse.redirect(accountUrl(req, "failed"), 303);
  if (pay.status === "paid") return NextResponse.redirect(accountUrl(req, "success"), 303);

  const tracker = pay.provider_ref ?? "";
  const sentTracker = p.get("tracker");
  if (sentTracker && sentTracker !== tracker) return NextResponse.redirect(accountUrl(req, "failed"), 303);

  const sig = p.get("sig");
  const paid = sig ? verifyReturn(tracker, sig) : await trackerPaid(tracker, pay.amount);
  if (!paid) return NextResponse.redirect(accountUrl(req, "failed"), 303);
  await markPaid(orderId, { provider_ref: p.get("reference") || tracker });
  return NextResponse.redirect(accountUrl(req, "success"), 303);
}

export const POST = async (req: Request) => handle(req, new URLSearchParams(await req.text()));
export const GET = (req: Request) => handle(req, new URL(req.url).searchParams);
