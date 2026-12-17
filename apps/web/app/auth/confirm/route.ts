import { NextResponse, type NextRequest } from "next/server";

import { sessionClient } from "@/lib/session";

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
  // The first of the two email-change links: the service accepted it and waits for the other one.
  if (settings && !code && params.get("message") && !params.get("error")) {
    return NextResponse.redirect(`${site}/settings?notice=email-half`);
  }
  // Cancelled at the provider, or refused by the sign-in service (for example no verified email).
  if (!code) return NextResponse.redirect(`${site}/login?notice=${oauth ? "oauth" : "link"}`);
  const client = await sessionClient();
  const { error } = await client.auth.exchangeCodeForSession(code);
  // A new account goes on from /setup to the dashboard once it has a measured brand.
  if (!error && settings) return NextResponse.redirect(`${site}/settings?notice=email`);
  if (!error) return NextResponse.redirect(`${site}/${oauth ? "dashboard" : "setup"}`);
  // Opened in another browser or on a phone: the address is confirmed, but the login is not here.
  return NextResponse.redirect(`${site}/login?notice=${oauth ? "oauth" : "confirmed"}`);
}
