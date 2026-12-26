import { NextResponse, type NextRequest } from "next/server";

import { authClient } from "@/lib/session";

/** Pages for people who are not, or not fully, signed in. */
const OPEN = ["/reset-password", "/login/code", "/start"];

/**
 * Renews the login before a page is drawn: pages themselves cannot store a new token. Without any
 * login it goes to the login page at once, which saves drawing a page. It gives no rights: the API
 * checks every request.
 */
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
  const { data } = await client.auth.getSession();
  // Only a page load is sent to the login page here. A form's request must reach its action, which
  // answers with a redirect the browser understands.
  const reads = request.method === "GET" || request.method === "HEAD";
  if (data.session || !reads || OPEN.includes(request.nextUrl.pathname)) return response;
  const login = NextResponse.redirect(new URL("/login", process.env.SITE_URL || request.url));
  for (const cookie of response.cookies.getAll()) login.cookies.set(cookie);
  return login;
}

/** Every page behind the login. A page that is missing here loses its login after an hour. */
export const config = {
  matcher: [
    "/admin/:path*",
    "/blog-writer/:path*",
    "/competitors/:path*",
    "/dashboard/:path*",
    "/help",
    "/improve/:path*",
    "/login/code",
    "/offsite/:path*",
    "/page-builder/:path*",
    "/queries/:path*",
    "/report/:path*",
    "/reset-password",
    "/results/:path*",
    "/scan/:path*",
    "/settings/:path*",
    "/setup/:path*",
    "/start",
  ],
};
