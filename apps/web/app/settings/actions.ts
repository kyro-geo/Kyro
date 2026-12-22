"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";

import { logOut } from "@/app/(auth)/actions";
import { api, type AccountProfile } from "@/lib/api";
import { sessionClient } from "@/lib/session";

export type SettingsState = { error?: string; done?: string };

const text = (form: FormData, name: string) => String(form.get(name) ?? "").trim();
const siteUrl = () => process.env.SITE_URL || "http://localhost:3000";

export async function saveProfile(_: SettingsState, form: FormData): Promise<SettingsState> {
  const reply = await api<AccountProfile>("PATCH", "/account/profile", {
    display_name: text(form, "display_name"),
    company: text(form, "company"),
    country: text(form, "country") || null,
    timezone: text(form, "timezone"),
    language: text(form, "language"),
  });
  if (!reply.ok) return { error: reply.problem.message };
  revalidatePath("/settings");
  return { done: "Profile saved." };
}

/**
 * Through the sign-in service. Links go to both the current and the new address, and the address
 * changes only once both are opened ("secure email change", on in Compose and in hosted Supabase).
 */
export async function changeEmail(_: SettingsState, form: FormData): Promise<SettingsState> {
  const email = text(form, "email");
  const client = await sessionClient();
  const { error } = await client.auth.updateUser(
    { email },
    { emailRedirectTo: `${siteUrl()}/auth/confirm?next=settings` },
  );
  if (error?.status === 429) return { error: "Too many tries. Wait a few minutes." };
  if (error?.code === "email_exists") return { error: "This address belongs to another account." };
  if (error) return { error: "Enter a valid email address." };
  return {
    done: `We sent a link to your current address and one to ${email}. Open both: your address changes after the second, and stays as it is until then.`,
  };
}

export async function changePassword(_: SettingsState, form: FormData): Promise<SettingsState> {
  const password = String(form.get("password") ?? "");
  if (password.length < 10) return { error: "Use a password of 10 or more characters." };
  if (password !== String(form.get("confirm") ?? ""))
    return { error: "The two passwords are not the same." };
  const client = await sessionClient();
  const { error } = await client.auth.updateUser({ password });
  if (error?.code === "same_password")
    return { error: "Choose a password you have not used here." };
  if (error?.code === "weak_password") return { error: "Choose a stronger password." };
  if (error?.code === "reauthentication_needed")
    return { error: "For your safety, sign out and sign in again, then change it." };
  if (error) return { error: "The password could not be changed. Try again in a few minutes." };
  return { done: "Password changed." };
}

/** Signs one device out. When it is this device, this browser is signed out too. */
export async function endSession(form: FormData): Promise<void> {
  const id = text(form, "session");
  const reply = await api("DELETE", `/account/sessions/${encodeURIComponent(id)}`);
  if (form.get("current") === "true") await logOut();
  redirect(
    reply.ok || reply.status === 404
      ? "/settings?tab=security"
      : "/settings?tab=security&notice=failed",
  );
}

export async function endOtherSessions(): Promise<void> {
  const reply = await api("POST", "/account/sessions/end-others");
  redirect(
    reply.ok ? "/settings?tab=security&notice=ended" : "/settings?tab=security&notice=failed",
  );
}

// Google connections (UC-30, FR-10.17, D-052). Each action names the brand; the API checks that it
// is the customer's own and that the plan allows it.
const CONNECTIONS = "/settings?tab=connections";
const brandPath = (form: FormData) => `/brands/${encodeURIComponent(text(form, "brand"))}/google`;

export async function startGoogle(form: FormData): Promise<void> {
  const reply = await api<{ url: string }>("POST", `${brandPath(form)}/connect`);
  if (reply.ok && reply.data.url.startsWith("https://accounts.google.com/"))
    redirect(reply.data.url);
  const notice = !reply.ok && reply.status === 429 ? "google-busy" : "google-failed";
  redirect(`${CONNECTIONS}&notice=${notice}`);
}

export async function chooseGoogle(form: FormData): Promise<void> {
  const product = text(form, "product") === "ga4" ? "ga4" : "gsc";
  const reply = await api("PUT", `${brandPath(form)}/${product}`, {
    property: text(form, "property"),
  });
  revalidatePath("/settings");
  redirect(`${CONNECTIONS}&notice=${reply.ok ? "google-chosen" : "google-failed"}`);
}

export async function disconnectGoogle(form: FormData): Promise<void> {
  const remove = form.get("delete_data") === "on";
  const reply = await api<{ revoked_at_google: boolean }>(
    "DELETE",
    `${brandPath(form)}?delete_data=${remove}`,
  );
  revalidatePath("/settings");
  const notice = !reply.ok
    ? "google-failed"
    : reply.data.revoked_at_google
      ? "google-disconnected"
      : "google-disconnected-here";
  redirect(`${CONNECTIONS}&notice=${notice}`);
}

// GitHub pull requests (FR-4.6, D-065). Kyro opens pull requests only and never merges them.
const githubPath = (form: FormData) => `/brands/${encodeURIComponent(text(form, "brand"))}/github`;

export async function startGitHub(form: FormData): Promise<void> {
  const reply = await api<{ url: string }>("POST", `${githubPath(form)}/connect`);
  if (reply.ok && reply.data.url.startsWith("https://github.com/apps/")) redirect(reply.data.url);
  const notice = reply.ok
    ? "github-failed"
    : reply.status === 429
      ? "github-busy"
      : reply.status === 402
        ? "github-plan"
        : "github-failed";
  redirect(`${CONNECTIONS}&notice=${notice}`);
}

export async function chooseGitHub(form: FormData): Promise<void> {
  const reply = await api("PUT", githubPath(form), { repository: text(form, "repository") });
  revalidatePath("/settings");
  redirect(`${CONNECTIONS}&notice=${reply.ok ? "github-chosen" : "github-failed"}`);
}

export async function disconnectGitHub(form: FormData): Promise<void> {
  const reply = await api("DELETE", githubPath(form));
  revalidatePath("/settings");
  redirect(`${CONNECTIONS}&notice=${reply.ok ? "github-disconnected" : "github-failed"}`);
}

// Delete account (FR-10.19, BR-17, D-078): the domain typed to confirm; the API stops any paid plan
// at Stripe first and deletes nothing if that fails.
export async function deleteAccount(_: SettingsState, form: FormData): Promise<SettingsState> {
  const reply = await api("POST", "/account/delete", { confirm: text(form, "confirm") });
  if (!reply.ok) return { error: reply.problem.message };
  const client = await sessionClient();
  await client.auth.signOut({ scope: "local" });
  redirect("/login?notice=deleted");
}
