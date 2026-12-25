"use server";

import { redirect } from "next/navigation";

import { api } from "@/lib/api";

// Every change goes through the API, which checks the role again and writes the audit log.
// The result comes back as a notice code from a fixed list (page.tsx), never as free text.

const text = (form: FormData, name: string) => String(form.get(name) ?? "").trim();
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const FLAG = /^[a-z][a-z0-9_]{0,99}$/;

type Reply = { ok: true } | { ok: false; status: number; problem: { code: string } };

/** Back to the tab with a notice code. A 404 is a missing item, or a role taken away: the page
 * checks the role again on load and answers 404 itself in that case. */
function back(tab: string, reply: Reply): never {
  const notice = reply.ok ? "done" : reply.status === 404 ? "missing" : reply.problem.code;
  redirect(`/admin?tab=${tab}&notice=${encodeURIComponent(notice)}`);
}

const refuse = (tab: string): never => redirect(`/admin?tab=${tab}&notice=missing`);

export async function retryJob(form: FormData) {
  const kind = text(form, "kind") === "probe" ? "probe" : "crawl";
  const id = text(form, "id");
  if (!UUID.test(id)) refuse("jobs");
  back("jobs", await api("POST", `/admin/jobs/${kind}/${id}/retry`));
}

export async function answerTicket(form: FormData) {
  const id = text(form, "id");
  if (!UUID.test(id)) refuse("tickets");
  back("tickets", await api("POST", `/admin/tickets/${id}/answer`, { body: text(form, "body") }));
}

export async function closeTicket(form: FormData) {
  const id = text(form, "id");
  if (!UUID.test(id)) refuse("tickets");
  back("tickets", await api("POST", `/admin/tickets/${id}/close`));
}

export async function resolveAlert(form: FormData) {
  const id = text(form, "id");
  if (!/^\d{1,18}$/.test(id)) refuse("overview");
  back("overview", await api("POST", `/admin/alerts/${id}/resolve`));
}

export async function setFlag(form: FormData) {
  const key = text(form, "key");
  if (!FLAG.test(key)) refuse("flags");
  back(
    "flags",
    await api("PUT", `/admin/flags/${key}`, { enabled: text(form, "enabled") === "true" }),
  );
}

/** For a customer who lost the phone (D-114). The runbook says how to check who asks. */
export async function removeSecondFactor(form: FormData) {
  const user = text(form, "user");
  if (!UUID.test(user) || form.get("checked") !== "on") refuse("users");
  back("users", await api("POST", `/admin/users/${user}/second-factor/remove`));
}

export async function grantCredits(form: FormData) {
  const user = text(form, "user");
  if (!UUID.test(user)) refuse("users");
  back(
    "users",
    await api("POST", `/admin/users/${user}/credits`, {
      credits: Number(text(form, "credits")),
      reason: text(form, "reason"),
      idempotency_key: text(form, "key"),
    }),
  );
}
