import { NextResponse, type NextRequest } from "next/server";

import { api, type GitHubStatus } from "@/lib/api";
import { CONNECT_COOKIE, connectionsAt, placeOf } from "@/lib/connections";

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
      ? await api<GitHubStatus>("POST", "/github/callback", {
          state,
          installation_id: installation,
          code: code.slice(0, 200),
        })
      : null;
  const notice = reply?.ok
    ? reply.data.repository
      ? "github-chosen"
      : "github-connected"
    : ((reply && NOTICES[reply.problem.code]) ?? "github-failed");
  const place = placeOf(request.cookies.get(CONNECT_COOKIE)?.value);
  const response = NextResponse.redirect(`${site}${connectionsAt(place)}&notice=${notice}`);
  response.cookies.delete(CONNECT_COOKIE);
  response.headers.set("Referrer-Policy", "no-referrer");
  response.headers.set("Cache-Control", "no-store");
  return response;
}
