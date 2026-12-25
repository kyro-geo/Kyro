import { NextResponse, type NextRequest } from "next/server";

import { sessionClient } from "@/lib/session";
import { siteHint } from "@/lib/site-hint";

/**
 * The link in the confirmation email ends here, after the sign-in service has checked it. So does
 * Google or GitHub sign-in (`via=oauth`), and the two links of an email change (`next=settings`).
 */
export async function GET(request: NextRequest) {
  const site = process.env.SITE_URL || "http://localhost:3000";
  const params = request.nextUrl.searchParams;
  const oauth = params.get("via") === "oauth";
  const code = params.get("code");
  const settings = params.get("next") === "settings";
  const reset = params.get("next") === "reset";
  // The first of the two email-change links: the service accepted it and waits for the other one.
  if (settings && !code && params.get("message") && !params.get("error")) {
    return NextResponse.redirect(`${site}/settings?notice=email-half`);
  }
  // A reset link that was used, is too old, or was opened in another browser.
  if (reset && !code) return NextResponse.redirect(`${site}/forgot-password?notice=link`);
  // Cancelled at the provider, or refused by the sign-in service (for example no verified email).
  if (!code) return NextResponse.redirect(`${site}/login?notice=${oauth ? "oauth" : "link"}`);
  const client = await sessionClient();
  const { error } = await client.auth.exchangeCodeForSession(code);
  if (reset)
    return NextResponse.redirect(
      `${site}${error ? "/forgot-password?notice=link" : "/reset-password"}`,
    );
  // A new account goes on from /setup to the dashboard once it has a measured brand.
  if (!error && settings) return NextResponse.redirect(`${site}/settings?notice=email`);
  if (!error && oauth) return NextResponse.redirect(`${site}/dashboard`);
  if (!error) {
    // The address typed on the landing page (FR-9.3), checked again before it is passed on.
    const typed = siteHint(params.get("site"));
    return NextResponse.redirect(
      `${site}/setup${typed ? `?site=${encodeURIComponent(typed)}` : ""}`,
    );
  }
  // Opened in another browser or on a phone: the address is confirmed, but the login is not here.
  return NextResponse.redirect(`${site}/login?notice=${oauth ? "oauth" : "confirmed"}`);
}
