import "server-only";

/**
 * Cloudflare Turnstile on sign-up (CLAUDE.md Section 6, D-113). The widget gives the browser a
 * token; this server asks Cloudflare whether it is real. The API checks the free scan the same way
 * (kyro_api/human_check.py).
 *
 * On a development computer without keys, Cloudflare's published test keys are used: they accept
 * everybody. A server that is not local never uses them. There the check is off unless
 * HUMAN_CHECK_ENABLED is "true" (D-133); once on, missing keys close sign-up and log an error.
 */
const VERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify";
/** https://developers.cloudflare.com/turnstile/troubleshooting/testing/ (read 25 December 2026) */
const TEST_SITE_KEY = "1x00000000000000000000AA";
const TEST_SECRET = "1x0000000000000000000000000000000AA";
const isTest = (key: string) => /^[123]x0{10,}/.test(key);

type Env = Record<string, string | undefined>;

/** A computer of the team: the site's own address is this computer, and Vercel does not run it. */
export function isLocal(env: Env = process.env): boolean {
  if (env.VERCEL) return false;
  // A hosted server that forgot SITE_URL must not count as local.
  if (!env.SITE_URL) return env.NODE_ENV === "development";
  try {
    const { hostname } = new URL(env.SITE_URL);
    return hostname === "localhost" || hostname === "127.0.0.1";
  } catch {
    return false;
  }
}

/** The team's choice for hosted servers (D-133). The API reads the same variable for free scans. */
export const humanCheckOff = (env: Env = process.env) =>
  !isLocal(env) && env.HUMAN_CHECK_ENABLED?.trim().toLowerCase() !== "true";

export function turnstileKeys(env: Env = process.env): { site: string; secret: string } | null {
  const site = (env.TURNSTILE_SITE_KEY ?? "").trim();
  const secret = (env.TURNSTILE_SECRET_KEY ?? "").trim();
  if (isLocal(env)) {
    if (site && secret) return { site, secret };
    return { site: TEST_SITE_KEY, secret: TEST_SECRET };
  }
  if (!site || !secret || isTest(site) || isTest(secret)) {
    console.error("turnstile_not_configured");
    return null;
  }
  return { site, secret };
}

/** The key for the widget. Null when the check is off, or cannot be done (humanCheckOff tells). */
export const turnstileSiteKey = () => (humanCheckOff() ? null : (turnstileKeys()?.site ?? null));

export type HumanCheck = "ok" | "failed" | "unavailable";

export async function checkHuman(token: string): Promise<HumanCheck> {
  if (humanCheckOff()) return "ok";
  const keys = turnstileKeys();
  if (!keys) return "unavailable";
  if (!token || token.length > 2048) return "failed";
  try {
    const response = await fetch(VERIFY_URL, {
      method: "POST",
      body: new URLSearchParams({ secret: keys.secret, response: token }),
      cache: "no-store",
      signal: AbortSignal.timeout(8000),
    });
    const answer = (await response.json()) as { success?: unknown } | null;
    return answer?.success === true ? "ok" : "failed";
  } catch {
    return "unavailable";
  }
}
