"use server";

import { revalidatePath } from "next/cache";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";

import { logOut } from "@/app/(auth)/actions";
import { api, type AccountProfile, type Notifications } from "@/lib/api";
import { CONNECT_COOKIE, connectionsAt, placeOf } from "@/lib/connections";
import { secondFactor, wrongCode } from "@/lib/second-factor";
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
  // The address is in the same form, but changes only once the new one is confirmed.
  const email = text(form, "email");
  if (!email || email === text(form, "email_now")) return { done: "Profile saved." };
  const sent = await changeEmail({}, form);
  return sent.error
    ? { ...sent, error: `Profile saved, but the email address was not changed. ${sent.error}` }
    : { done: `Profile saved. ${sent.done}` };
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

export type TwoFactorSetup = SettingsState & { factor?: string; qr?: string; secret?: string };

/** Step 1 of turning it on: a new key, shown once. Nothing changes until a code confirms it. */
export async function startTwoFactor(): Promise<TwoFactorSetup> {
  const failed = { error: "Two-factor sign-in could not be set up. Try again in a few minutes." };
  const client = await sessionClient();
  const { data: known, error: unread } = await client.auth.mfa.listFactors();
  if (unread) return failed;
  // Left over from a set-up that was never finished.
  for (const factor of known.all)
    if (factor.status === "unverified") await client.auth.mfa.unenroll({ factorId: factor.id });
  const { data, error } = await client.auth.mfa.enroll({
    factorType: "totp",
    friendlyName: "Authenticator app",
    issuer: "Kyro",
  });
  if (error) return failed;
  const svg = data.totp.qr_code.slice(data.totp.qr_code.indexOf("<"));
  return {
    factor: data.id,
    // Shown as a picture (<img>), so nothing in it can run.
    qr: `data:image/svg+xml;base64,${Buffer.from(svg).toString("base64")}`,
    secret: data.totp.secret,
  };
}

/** Step 2: the first code turns it on. The sign-in service then ends every other session. */
export async function confirmTwoFactor(_: SettingsState, form: FormData): Promise<SettingsState> {
  const client = await sessionClient();
  const error = await wrongCode(client, text(form, "factor"), text(form, "code"));
  if (error) return { error };
  redirect("/settings?tab=security&notice=two-factor-on");
}

export async function turnOffTwoFactor(_: SettingsState, form: FormData): Promise<SettingsState> {
  const client = await sessionClient();
  const { factor } = await secondFactor(client);
  if (factor) {
    const wrong = await wrongCode(client, factor, text(form, "code"));
    if (wrong) return { error: wrong };
    const { error } = await client.auth.mfa.unenroll({ factorId: factor });
    if (error) return { error: "It could not be turned off. Try again in a few minutes." };
  }
  redirect("/settings?tab=security&notice=two-factor-off");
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
/** Back to the page the form was on: Settings, or the Connections step of setup. */
const back = (form: FormData, notice: string): never =>
  redirect(`${connectionsAt(placeOf(form.get("from")))}&notice=${notice}`);

/** Kept for the way back from Google or GitHub, which know nothing about Kyro's pages. */
async function rememberPlace(form: FormData): Promise<void> {
  (await cookies()).set(CONNECT_COOKIE, placeOf(form.get("from")), {
    httpOnly: true,
    sameSite: "lax",
    secure: (process.env.SITE_URL ?? "").startsWith("https://"),
    maxAge: 20 * 60,
    path: "/",
  });
}

const brandPath = (form: FormData) => `/brands/${encodeURIComponent(text(form, "brand"))}/google`;

export async function startGoogle(form: FormData): Promise<void> {
  const reply = await api<{ url: string }>("POST", `${brandPath(form)}/connect`);
  if (reply.ok && reply.data.url.startsWith("https://accounts.google.com/")) {
    await rememberPlace(form);
    redirect(reply.data.url);
  }
  const notice = !reply.ok && reply.status === 429 ? "google-busy" : "google-failed";
  back(form, notice);
}

export async function chooseGoogle(form: FormData): Promise<void> {
  const product = text(form, "product") === "ga4" ? "ga4" : "gsc";
  const reply = await api("PUT", `${brandPath(form)}/${product}`, {
    property: text(form, "property"),
  });
  revalidatePath("/settings");
  back(form, reply.ok ? "google-chosen" : "google-failed");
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
  back(form, notice);
}

// GitHub pull requests (FR-4.6, D-065). Kyro opens pull requests only and never merges them.
const githubPath = (form: FormData) => `/brands/${encodeURIComponent(text(form, "brand"))}/github`;

export async function startGitHub(form: FormData): Promise<void> {
  const reply = await api<{ url: string }>("POST", `${githubPath(form)}/connect`);
  if (reply.ok && reply.data.url.startsWith("https://github.com/apps/")) {
    await rememberPlace(form);
    redirect(reply.data.url);
  }
  const notice = reply.ok
    ? "github-failed"
    : reply.status === 429
      ? "github-busy"
      : reply.status === 402
        ? "github-plan"
        : "github-failed";
  back(form, notice);
}

export async function chooseGitHub(form: FormData): Promise<void> {
  const reply = await api("PUT", githubPath(form), { repository: text(form, "repository") });
  revalidatePath("/settings");
  back(form, reply.ok ? "github-chosen" : "github-failed");
}

export async function disconnectGitHub(form: FormData): Promise<void> {
  const reply = await api("DELETE", githubPath(form));
  revalidatePath("/settings");
  back(form, reply.ok ? "github-disconnected" : "github-failed");
}

// Plan & billing (FR-10.5, FR-10.6, FR-10.16, D-074). Each action only asks Stripe or
// Safepay; the plan, credits and add-ons change when the provider confirms the payment.
const BILLING = "/settings?tab=billing";
const PAYMENT_PAGES = [
  "https://checkout.stripe.com/",
  "https://billing.stripe.com/",
  "https://sandbox.api.getsafepay.com/embedded/",
];

function billingNotice(reply: { ok: boolean; status?: number; problem?: { code: string } }) {
  if (reply.ok) return "billing-pending";
  const code = reply.problem?.code ?? "";
  if (code === "payment_declined" || code === "payment_declined_schedule_cancelled") return code;
  if (reply.status === 402) return "billing-plan";
  if (reply.status === 503) return "billing-not-set-up";
  if (["pkr_not_open", "already_subscribed", "change_at_renewal"].includes(code)) return code;
  return "billing-failed";
}

async function toPayment(path: string, body: unknown): Promise<void> {
  const reply = await api<{ url: string }>("POST", path, body);
  if (reply.ok && PAYMENT_PAGES.some((page) => reply.data.url.startsWith(page))) {
    redirect(reply.data.url);
  }
  redirect(`${BILLING}&notice=${reply.ok ? "billing-failed" : billingNotice(reply)}`);
}

export async function startCheckout(form: FormData): Promise<void> {
  await toPayment("/billing/checkout", {
    plan: text(form, "plan"),
    period: text(form, "period"),
    currency: text(form, "currency"),
  });
}

export async function changePlan(form: FormData): Promise<void> {
  const keep = text(form, "keep_brand_id");
  const reply = await api<{ status: string }>("POST", "/billing/change-plan", {
    plan: text(form, "plan"),
    period: text(form, "period"),
    when: text(form, "when") || "now",
    keep_brand_id: keep || null,
  });
  revalidatePath("/settings");
  const notice = reply.ok && reply.data.status === "scheduled" ? "billing-scheduled" : null;
  redirect(`${BILLING}&notice=${notice ?? billingNotice(reply)}`);
}

export async function undoScheduledChange(): Promise<void> {
  const reply = await api("DELETE", "/billing/scheduled-change");
  revalidatePath("/settings");
  redirect(`${BILLING}&notice=${reply.ok ? "billing-undone" : billingNotice(reply)}`);
}

export async function cancelPlan(form: FormData): Promise<void> {
  const keep = text(form, "keep") === "yes";
  const reply = await api(keep ? "DELETE" : "POST", "/billing/cancel");
  revalidatePath("/settings");
  const done = keep ? "billing-kept" : "billing-cancelled";
  redirect(`${BILLING}&notice=${reply.ok ? done : billingNotice(reply)}`);
}

export async function openPortal(): Promise<void> {
  await toPayment("/billing/portal", undefined);
}

export async function buyTopUp(form: FormData): Promise<void> {
  await toPayment("/billing/topup", { currency: text(form, "currency") || "USD" });
}

export async function setExtraQuestions(form: FormData): Promise<void> {
  const reply = await api("POST", "/billing/addons", { quantity: Number(text(form, "quantity")) });
  revalidatePath("/settings");
  redirect(`${BILLING}&notice=${billingNotice(reply)}`);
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

/** API-52: the weekly email switch (FR-10.18). The server refuses it on a plan without it. */
export async function saveNotifications(_: SettingsState, form: FormData): Promise<SettingsState> {
  const reply = await api<Notifications>("PUT", "/account/notifications", {
    weekly_email: form.get("weekly_email") === "on",
  });
  if (!reply.ok) return { error: reply.problem.message };
  revalidatePath("/settings");
  return { done: "Saved." };
}

/** API-52: one alert switch (FR-10.18). Only switches the server lists as available are shown. */
export async function saveAlert(_: SettingsState, form: FormData): Promise<SettingsState> {
  const id = String(form.get("id") ?? "");
  if (!/^(alert_[a-z_]+|pdf_report)$/.test(id)) return { error: "This setting cannot be changed." };
  const reply = await api<Notifications>("PUT", "/account/notifications", {
    [id]: form.get("on") === "on",
  });
  if (!reply.ok) return { error: reply.problem.message };
  revalidatePath("/settings");
  return { done: "Saved." };
}
