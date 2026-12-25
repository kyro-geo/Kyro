import "server-only";

import { enabledFrom, type Provider } from "./providers";

/**
 * Which outside sign-ins the sign-in service has switched on. If it cannot be asked, none count as
 * on: the customer is told to use their email, and no button leads to an error page.
 */
export async function enabledProviders(): Promise<Provider[]> {
  const base = process.env.SUPABASE_URL || "http://localhost:54321";
  try {
    const response = await fetch(`${base}/auth/v1/settings`, {
      headers: { apikey: process.env.SUPABASE_ANON_KEY || "local" },
      cache: "no-store",
      signal: AbortSignal.timeout(2000),
    });
    return response.ok ? enabledFrom(await response.json()) : [];
  } catch {
    return [];
  }
}
