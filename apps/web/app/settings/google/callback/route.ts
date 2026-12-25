import { NextResponse, type NextRequest } from "next/server";

import { api } from "@/lib/api";
import { CONNECT_COOKIE, connectionsAt, placeOf } from "@/lib/connections";

/**
 * Google sends the customer back here after the consent screen (UC-30, D-052). The API checks that
 * the state belongs to this signed-in customer, used once and within ten minutes, then exchanges
 * the code. The code never stays in the address bar or reaches another site: the answer is a
 * redirect with no referrer, and this route loads no page.
 */
const NOTICES: Record<string, string> = {
  google_state_invalid: "google-expired",
  google_consent_denied: "google-denied",
  google_no_access: "google-no-access",
  plan_required: "google-plan",
};

export async function GET(request: NextRequest) {
  const site = process.env.SITE_URL || "http://localhost:3000";
  const params = request.nextUrl.searchParams;
  const state = params.get("state") ?? "";
  const reply =
    state.length >= 20
      ? await api<{ brand_id: string }>("POST", "/google/callback", {
          state,
          code: params.get("code") || null,
          error: params.get("error")?.slice(0, 200) || null,
        })
      : null;
  const notice = reply?.ok
    ? "google-connected"
    : ((reply && NOTICES[reply.problem.code]) ?? "google-failed");
  const place = placeOf(request.cookies.get(CONNECT_COOKIE)?.value);
  const response = NextResponse.redirect(`${site}${connectionsAt(place)}&notice=${notice}`);
  response.cookies.delete(CONNECT_COOKIE);
  response.headers.set("Referrer-Policy", "no-referrer");
  response.headers.set("Cache-Control", "no-store");
  return response;
}
