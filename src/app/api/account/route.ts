import { NextResponse } from "next/server";
import { admin, stripe, userFromRequest } from "@/lib/billing/server";

/**
 * DELETE /api/account: permanently deletes the signed-in user.
 * Cancels any live Stripe subscription first so the card is never charged again;
 * subscriptions/payments rows go with the user via `on delete cascade`.
 */
export async function DELETE(req: Request) {
  const user = await userFromRequest(req);
  if (!user) return NextResponse.json({ detail: "Not signed in" }, { status: 401 });

  const db = admin();
  const { data: sub } = await db.from("subscriptions").select("stripe_subscription_id").eq("user_id", user.id).maybeSingle();
  if (sub?.stripe_subscription_id) {
    try {
      await stripe().subscriptions.cancel(sub.stripe_subscription_id);
    } catch (e) {
      // Already cancelled/missing in Stripe is fine; anything else blocks deletion so we never orphan a paying subscription.
      if ((e as { code?: string }).code !== "resource_missing")
        return NextResponse.json({ detail: "Couldn't cancel your Stripe subscription. Try again or contact support.", code: "stripe_cancel_failed" }, { status: 502 });
    }
  }

  const { error } = await db.auth.admin.deleteUser(user.id);
  if (error) return NextResponse.json({ detail: error.message }, { status: 500 });
  return NextResponse.json({ ok: true });
}
