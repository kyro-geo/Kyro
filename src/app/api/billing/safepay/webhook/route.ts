import { NextResponse } from "next/server";
import { admin, markPaid } from "@/lib/billing/server";
import { verifyWebhook } from "@/lib/billing/safepay";

/** Backup confirmation in case the user closes the tab before the redirect. Bad signature -> 400. */
export async function POST(req: Request) {
  const body = await req.json().catch(() => null);
  if (!body?.data || !verifyWebhook(body.data, req.headers.get("x-sfpy-signature") ?? ""))
    return NextResponse.json({ detail: "Invalid signature" }, { status: 400 });
  const tracker: string = body.data.tracker ?? body.data.token ?? "";
  if (body.type === "payment:created" || body.data.state === "PAID" || body.data.state === "TRACKER_ENDED") {
    const { data: pay } = await admin().from("payments").select("id").eq("provider", "safepay").eq("provider_ref", tracker).maybeSingle();
    if (pay) await markPaid(pay.id, { provider_ref: tracker });
  }
  return NextResponse.json({ received: true });
}
