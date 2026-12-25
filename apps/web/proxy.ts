import { NextResponse, type NextRequest } from "next/server";

import { authClient } from "@/lib/session";

/** Renews the login before a page is drawn. It decides nothing: the API checks every request. */
export async function proxy(request: NextRequest) {
  let response = NextResponse.next({ request });
  const client = authClient(
    {
      getAll: () => request.cookies.getAll(),
      setAll: (changes, headers) => {
        for (const { name, value } of changes) request.cookies.set(name, value);
        response = NextResponse.next({ request });
        for (const { name, value, options } of changes) response.cookies.set(name, value, options);
        for (const [name, value] of Object.entries(headers ?? {}))
          response.headers.set(name, value);
      },
    },
    request.headers.get("user-agent"),
  );
  await client.auth.getSession();
  return response;
}

export const config = {
  matcher: [
    "/dashboard/:path*",
    "/setup/:path*",
    "/settings/:path*",
    "/help",
    "/admin/:path*",
    "/reset-password",
    "/login/code",
  ],
};
