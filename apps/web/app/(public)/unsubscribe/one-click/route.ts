import { unsubscribe } from "@/lib/api";

/**
 * RFC 8058 one-click unsubscribe: mail apps POST `List-Unsubscribe=One-Click` here with no cookies
 * and no page. The signed token in the address is the only proof, so no CSRF check applies: a
 * forged request can only unsubscribe the owner of a valid token (D-083).
 */
export async function POST(request: Request): Promise<Response> {
  const token = new URL(request.url).searchParams.get("token");
  // RFC 8058: the mail app sends exactly this field; anything else is not a one-click request.
  const body = new URLSearchParams(await request.text().catch(() => ""));
  const oneClick = body.get("List-Unsubscribe") === "One-Click";
  const result = token && oneClick ? await unsubscribe(token) : "invalid";
  const headers = { "Cache-Control": "no-store", "Content-Type": "text/plain; charset=utf-8" };
  if (result === "invalid")
    return new Response("This unsubscribe link is not valid.", { status: 400, headers });
  if (result === "failed") return new Response("Please try again later.", { status: 503, headers });
  return new Response("Unsubscribed.", { status: 200, headers });
}
