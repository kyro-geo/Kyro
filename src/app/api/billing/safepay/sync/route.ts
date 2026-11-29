import { NextResponse } from "next/server";
import { admin, markPaid, userFromRequest } from "@/lib/billing/server";
import { trackerPaid } from "@/lib/billing/safepay";

/**
 * POST: confirm the signed-in user's pending Safepay payments by asking Safepay directly.
 * Covers the case where Safepay's page doesn't redirect back (seen in sandbox) and no webhook is set up.
 */
export async function POST(req: Request) {
  const user = await userFromRequest(req);
  if (!user) return NextResponse.json({ detail: "Not signed in" }, { status: 401 });
  const since = new Date(Date.now() - 2 * 864e5).toISOString();
  const { data: pending } = await admin().from("payments").select("id,amount,provider_ref")
    .eq("user_id", user.id).eq("provider", "safepay").eq("status", "pending").gte("created_at", since);
  let confirmed = 0;
  for (const p of pending ?? []) {
    if (p.provider_ref && (await trackerPaid(p.provider_ref, p.amount))) {
      await markPaid(p.id, { provider_ref: p.provider_ref });
      confirmed++;
    }
  }
  return NextResponse.json({ confirmed });
}
