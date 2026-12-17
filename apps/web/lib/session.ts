import "server-only";

import { createServerClient, type CookieMethodsServer } from "@supabase/ssr";
import { cookies } from "next/headers";

/**
 * Sign-in runs on the server only. The browser never sees a token: the cookies are HTTP-only, so a
 * script on the page cannot read them (SEC-1, D-031).
 */
export function authClient(store: CookieMethodsServer) {
  return createServerClient(
    process.env.SUPABASE_URL || "http://localhost:54321",
    // Public by design. The local sign-in service does not check it.
    process.env.SUPABASE_ANON_KEY || "local",
    {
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
  return authClient({
    getAll: () => store.getAll(),
    setAll: (changes) => {
      try {
        for (const { name, value, options } of changes) store.set(name, value, options);
      } catch {
        // Pages cannot set cookies. proxy.ts has already renewed the session.
      }
    },
  });
}

/** The login token for the API, which checks it. Null when nobody is signed in. */
export async function accessToken(): Promise<string | null> {
  const client = await sessionClient();
  const { data } = await client.auth.getSession();
  return data.session?.access_token ?? null;
}
