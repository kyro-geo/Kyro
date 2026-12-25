import "server-only";

import { api } from "@/lib/api";
import type { sessionClient } from "@/lib/session";

type Client = Awaited<ReturnType<typeof sessionClient>>;

/**
 * Two-factor sign-in with an authenticator app (FR-10.1, API-55, D-114). The sign-in service keeps
 * the secret and checks the codes. The API refuses a session that still owes its code, so a page
 * that forgets to ask shows nothing.
 */
export async function secondFactor(client: Client) {
  // From the service, not from the cookie, which may be older than a change on another device.
  const { data, error } = await client.auth.getUser();
  // No answer at all: the error page, not "your session has ended".
  if (error && !error.status) throw new Error("sign-in service unavailable");
  const verified = data.user?.factors?.filter((one) => one.status === "verified") ?? [];
  const level = await client.auth.mfa.getAuthenticatorAssuranceLevel();
  return {
    signedIn: Boolean(data.user),
    // Kyro sets up authenticator apps only. Another kind still counts, as it does for the API.
    factor: verified.find((one) => one.factor_type === "totp")?.id ?? null,
    owesCode: verified.length > 0 && level.data?.currentLevel !== "aal2",
  };
}

/** Null when the code is right. Every try is counted first (10 an hour for each account). */
export async function wrongCode(
  client: Client,
  factorId: string,
  typed: string,
): Promise<string | null> {
  const code = typed.replace(/\s/g, "");
  if (!/^\d{6}$/.test(code)) return "Enter the 6 digits that your authenticator app shows.";
  const counted = await api("POST", "/account/second-factor/attempts");
  if (!counted.ok) return counted.problem.message;
  const { error } = await client.auth.mfa.challengeAndVerify({ factorId, code });
  if (!error) return null;
  if (error.status === 429) return "Too many tries. Wait a few minutes, then try again.";
  if (error.code === "mfa_factor_not_found")
    return "This set-up was started again somewhere else. Reload the page and start again.";
  if (error.code === "mfa_verification_failed")
    return "This code is not right, or it has expired. Enter the one your app shows now.";
  return "The code could not be checked. Try again in a few minutes.";
}
