import "server-only";

import { createServerClient, type CookieMethodsServer } from "@supabase/ssr";
import { cookies, headers } from "next/headers";
import { cache } from "react";

/**
 * Sign-in runs on the server only. The browser never sees a token: the cookies are HTTP-only, so a
 * script on the page cannot read them (SEC-1, D-031).
 */
export function authClient(store: CookieMethodsServer, userAgent?: string | null) {
  return createServerClient(
    process.env.SUPABASE_URL || "http://localhost:54321",
    // Public by design. The local sign-in service does not check it.
    process.env.SUPABASE_ANON_KEY || "local",
    {
      // Sign-in runs here, not in the browser: pass the browser's name on, so the session list in
      // Settings shows "Chrome on Windows" rather than this server.
      global: userAgent ? { headers: { "User-Agent": userAgent } } : undefined,
      cookies: store,
      cookieOptions: {
        httpOnly: true,
        sameSite: "lax",
        secure: (process.env.SITE_URL ?? "").startsWith("https://"),
        path: "/",
      },
    },
  );
}

export async function sessionClient() {
  const store = await cookies();
  const userAgent = (await headers()).get("user-agent");
  return authClient(
    {
      getAll: () => store.getAll(),
      setAll: (changes) => {
        try {
          for (const { name, value, options } of changes) store.set(name, value, options);
        } catch {
          // Pages cannot set cookies. proxy.ts has already renewed the session.
        }
      },
    },
    userAgent,
  );
}

/** The login token for the API, which checks it. Null when nobody is signed in. Read once for each
 * page, however many requests the page makes. */
export const accessToken = cache(async (): Promise<string | null> => {
  const client = await sessionClient();
  const { data } = await client.auth.getSession();
  return data.session?.access_token ?? null;
});

/**
 * Whether this browser holds a login, for the links on public pages only: it proves nothing. It reads
 * the cookie's name and never the session, because reading an old session renews it, and a page
 * cannot store the renewed one: that would end the login.
 */
export async function hasLogin(): Promise<boolean> {
  return (await cookies()).getAll().some(({ name }) => /^sb-.+-auth-token(\.\d+)?$/.test(name));
}
