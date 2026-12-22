"use server";

import { redirect } from "next/navigation";

import { isProvider } from "@/lib/providers";
import { sessionClient } from "@/lib/session";
import { siteHint } from "@/lib/site-hint";

export type AuthState = { error?: string; sentTo?: string; resent?: boolean };

const siteUrl = () => process.env.SITE_URL || "http://localhost:3000";
const text = (form: FormData, name: string) => String(form.get(name) ?? "").trim();

const TOO_MANY = "Too many tries. Wait a few minutes, then try again.";
const UNAVAILABLE = "Sign-in is not available right now. Try again in a few minutes.";

export async function signUp(_: AuthState, form: FormData): Promise<AuthState> {
  const email = text(form, "email");
  const password = String(form.get("password") ?? "");
  if (password.length < 10) return { error: "Use a password of 10 or more characters." };
  const site = siteHint(form.get("site"));
  const next = site ? `?site=${encodeURIComponent(site)}` : "";
  const client = await sessionClient();
  const { error } = await client.auth.signUp({
    email,
    password,
    options: { emailRedirectTo: `${siteUrl()}/auth/confirm${next}` },
  });
  if (error) {
    if (error.code === "weak_password") return { error: "Choose a stronger password." };
    if (error.code === "email_address_invalid" || error.code === "validation_failed")
      return { error: "Enter a valid email address." };
    if (error.status === 429) return { error: TOO_MANY };
    if (error.code !== "user_already_exists") return { error: UNAVAILABLE };
  }
  // The same answer for a known address, so nobody can find out who has an account.
  return { sentTo: email };
}

export async function resendConfirmation(_: AuthState, form: FormData): Promise<AuthState> {
  const email = text(form, "email");
  const client = await sessionClient();
  const { error } = await client.auth.resend({
    type: "signup",
    email,
    options: { emailRedirectTo: `${siteUrl()}/auth/confirm` },
  });
  if (error?.status === 429) return { sentTo: email, error: TOO_MANY };
  return { sentTo: email, resent: true };
}

export async function logIn(_: AuthState, form: FormData): Promise<AuthState> {
  const email = text(form, "email");
  const client = await sessionClient();
  const { error } = await client.auth.signInWithPassword({
    email,
    password: String(form.get("password") ?? ""),
  });
  if (error?.code === "email_not_confirmed") return { sentTo: email };
  if (error?.status === 429) return { error: TOO_MANY };
  if (error && error.status && error.status < 500)
    return { error: "The email or the password is not right." };
  if (error) return { error: UNAVAILABLE };
  redirect("/dashboard");
}

export async function logOut(): Promise<void> {
  const client = await sessionClient();
  await client.auth.signOut({ scope: "local" });
  redirect("/login");
}

/**
 * Google or GitHub sign-in. The sign-in service sends the person to the provider and back to
 * /auth/confirm with a one-time code; the code verifier stays in an HTTP-only cookie (PKCE). An
 * identity with the same verified email opens the same account (FR-10.1, FT-76).
 */
export async function continueWith(form: FormData): Promise<void> {
  const provider = form.get("provider");
  if (!isProvider(provider)) redirect("/login?notice=oauth");
  const client = await sessionClient();
  const { data, error } = await client.auth.signInWithOAuth({
    provider,
    options: { redirectTo: `${siteUrl()}/auth/confirm?via=oauth`, skipBrowserRedirect: true },
  });
  if (error || !data.url) redirect("/login?notice=oauth");
  redirect(data.url);
}
