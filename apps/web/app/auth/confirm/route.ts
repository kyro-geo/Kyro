import { NextResponse, type NextRequest } from "next/server";

import { sessionClient } from "@/lib/session";

/** The link in the confirmation email ends here, after the sign-in service has checked it. */
export async function GET(request: NextRequest) {
  const site = process.env.SITE_URL || "http://localhost:3000";
  const code = request.nextUrl.searchParams.get("code");
  if (!code) return NextResponse.redirect(`${site}/login?notice=link`);
  const client = await sessionClient();
  const { error } = await client.auth.exchangeCodeForSession(code);
  // Opened in another browser or on a phone: the address is confirmed, but the login is not here.
  return NextResponse.redirect(error ? `${site}/login?notice=confirmed` : `${site}/setup`);
}
