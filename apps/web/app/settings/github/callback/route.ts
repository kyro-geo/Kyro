import { NextResponse, type NextRequest } from "next/server";

import { api } from "@/lib/api";

/**
 * GitHub sends the customer back here after installing the App (D-065). The API checks that the
 * state is this customer's, unused and recent, and uses GitHub's one-time code to prove which
 * repositories their own GitHub account can push to. The code never stays in the address bar:
 * the answer is a redirect with no referrer, and this route loads no page.
 */
const NOTICES: Record<string, string> = {
  github_state_invalid: "github-expired",
  github_not_yours: "github-not-yours",
  github_code_invalid: "github-expired",
  plan_required: "github-plan",
};

export async function GET(request: NextRequest) {
  // The site's own origin when SITE_URL is unset, so a missing setting never sends users to localhost.
  const site = process.env.SITE_URL || request.nextUrl.origin;
  const params = request.nextUrl.searchParams;
  const state = params.get("state") ?? "";
  const installation = Number(params.get("installation_id") ?? "");
  const code = params.get("code") ?? "";
  const reply =
    state.length >= 20 && Number.isSafeInteger(installation) && installation > 0 && code
      ? await api<{ brand_id: string }>("POST", "/github/callback", {
          state,
          installation_id: installation,
          code: code.slice(0, 200),
        })
      : null;
  const notice = reply?.ok
    ? "github-connected"
    : ((reply && NOTICES[reply.problem.code]) ?? "github-failed");
  const response = NextResponse.redirect(`${site}/settings?tab=connections&notice=${notice}`);
  response.headers.set("Referrer-Policy", "no-referrer");
  response.headers.set("Cache-Control", "no-store");
  return response;
}
