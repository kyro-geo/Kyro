"use server";

import { redirect } from "next/navigation";

import { planChoice, planQuery, startPath } from "@/lib/plan-choice";
import { isProvider } from "@/lib/providers";
import { secondFactor, wrongCode } from "@/lib/second-factor";
import { enabledProviders } from "@/lib/sign-in-options";
import { sessionClient } from "@/lib/session";
import { siteHint } from "@/lib/site-hint";
import { TERMS_VERSION } from "@/lib/terms";
import { checkHuman } from "@/lib/turnstile";

/** `error` is new in every answer, so a form can see that the server answered again. */
export type AuthState = { error?: string; sentTo?: string; resent?: boolean };

const siteUrl = () => process.env.SITE_URL || "http://localhost:3000";
const text = (form: FormData, name: string) => String(form.get(name) ?? "").trim();

const choiceOf = (form: FormData) => planChoice((name) => form.get(name));

/** The page that the emailed link opens, with what the visitor chose before sign-up. */
function confirmUrl(form: FormData): string {
  const query = new URLSearchParams(planQueryOf(form));
  const site = siteHint(form.get("site"));
  if (site) query.set("site", site);
  return `${siteUrl()}/auth/confirm${query.size ? `?${query.toString()}` : ""}`;
}
function planQueryOf(form: FormData): string {
  const choice = choiceOf(form);
  return choice ? planQuery(choice) : "";
}

/** The sign-in service reads 72 bytes at most. In Urdu script a letter takes two. */
function passwordProblem(password: string): string | null {
  if (password.length < 10) return "Use a password of 10 or more characters.";
  if (new TextEncoder().encode(password).length > 72)
    return "This password is too long. Use a shorter one.";
  return null;
}

const TOO_MANY = "Too many tries. Wait a few minutes, then try again.";
const UNAVAILABLE = "Sign-in is not available right now. Try again in a few minutes.";

export async function signUp(_: AuthState, form: FormData): Promise<AuthState> {
  const email = text(form, "email");
  const password = String(form.get("password") ?? "");
  const name = text(form, "full_name").replace(/\p{Cc}/gu, "");
  if (!name || name.length > 200) return { error: "Enter your full name." };
  const wrong = passwordProblem(password);
  if (wrong) return { error: wrong };
  if (form.get("terms") !== "on")
    return { error: "Accept the Terms and the Privacy Policy to create an account." };
  // Last, because the check can be used only once.
  const human = await checkHuman(String(form.get("human_proof") ?? ""));
  if (human === "unavailable")
    return { error: "New accounts are not open right now. Try again in a few minutes." };
  if (human === "failed")
    return { error: "We could not check that you are a person. Please try again." };
  const client = await sessionClient();
  const { error } = await client.auth.signUp({
    email,
    password,
    options: {
      emailRedirectTo: confirmUrl(form),
      // The database stores both with the new account (migration 20261227100000).
      data: { full_name: name, terms_version: TERMS_VERSION },
    },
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
    options: { emailRedirectTo: confirmUrl(form) },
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
  redirect(startPath(choiceOf(form), "/dashboard"));
}

/**
 * A reset link by email (FR-10.1). The answer never says whether an account exists. The link works
 * once, and only in the browser that asked for it: the other half of the key stays in a cookie.
 */
export async function requestReset(_: AuthState, form: FormData): Promise<AuthState> {
  const email = text(form, "email");
  if (!/^[^\s@]+@[^\s@]+$/.test(email)) return { error: "Enter a valid email address." };
  const client = await sessionClient();
  const { error } = await client.auth.resetPasswordForEmail(email, {
    redirectTo: `${siteUrl()}/auth/confirm?next=reset`,
  });
  if (error?.code === "email_address_invalid" || error?.code === "validation_failed")
    return { error: "Enter a valid email address." };
  // These two come before the service looks for the account.
  if (error?.code === "over_request_rate_limit") return { error: TOO_MANY };
  if (error && !error.status)
    return { error: "Reset emails are not available right now. Try again in a few minutes." };
  // Any other error comes from sending the email, which happens only when the account exists. It
  // goes to the log, because showing it would say so.
  if (error) console.error("reset_email_failed", error.code ?? error.status);
  return { sentTo: email };
}

/** After the link: this browser is signed in for the reset. Every other session ends. */
export async function resetPassword(_: AuthState, form: FormData): Promise<AuthState> {
  const password = String(form.get("password") ?? "");
  const wrong = passwordProblem(password);
  if (wrong) return { error: wrong };
  if (password !== String(form.get("confirm") ?? ""))
    return { error: "The two passwords are not the same." };
  const client = await sessionClient();
  const { data, error: unread } = await client.auth.getUser();
  if (unread && !unread.status) return { error: UNAVAILABLE }; // No answer, so nothing is known.
  if (!data.user) redirect("/forgot-password?notice=link");
  const { error } = await client.auth.updateUser({ password });
  if (error?.code === "same_password")
    return { error: "Choose a password you have not used here." };
  if (error?.code === "weak_password") return { error: "Choose a stronger password." };
  if (error?.code === "insufficient_aal") redirect("/login/code?next=reset");
  if (error?.status === 429) return { error: TOO_MANY };
  if (error) return { error: "The password could not be changed. Ask for a new link." };
  await client.auth.signOut({ scope: "others" });
  redirect("/dashboard");
}

/** The second step of sign-in (D-114): the code from the authenticator app. */
export async function enterCode(_: AuthState, form: FormData): Promise<AuthState> {
  const client = await sessionClient();
  const { signedIn, factor, owesCode } = await secondFactor(client);
  if (!signedIn) redirect("/login?notice=ended");
  if (owesCode) {
    if (!factor) return { error: "This account needs help from Kyro to sign in." };
    const error = await wrongCode(client, factor, text(form, "code"));
    if (error) return { error };
  }
  redirect(form.get("next") === "reset" ? "/reset-password" : "/dashboard");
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
  // Asked first: a provider that is off would show the customer an error page in raw text.
  if (!(await enabledProviders()).includes(provider)) redirect(`/login?notice=${provider}-off`);
  const client = await sessionClient();
  const chosen = planQueryOf(form);
  const { data, error } = await client.auth.signInWithOAuth({
    provider,
    options: {
      redirectTo: `${siteUrl()}/auth/confirm?via=oauth${chosen && `&${chosen}`}`,
      skipBrowserRedirect: true,
    },
  });
  if (error || !data.url) redirect("/login?notice=oauth");
  redirect(data.url);
}
