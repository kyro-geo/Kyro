"use server";

import { redirect } from "next/navigation";

import { api } from "@/lib/api";

// Every change goes through the API, which checks the role again and writes the audit log.
// The result comes back as a notice code from a fixed list (page.tsx), never as free text.

const text = (form: FormData, name: string) => String(form.get(name) ?? "").trim();

function back(tab: string, ok: boolean, status: number, code?: string): never {
  if (status === 404) redirect("/admin?notice=gone");
  redirect(`/admin?tab=${tab}&notice=${ok ? "done" : (code ?? "failed")}`);
}

export async function retryJob(form: FormData) {
  const kind = text(form, "kind") === "probe" ? "probe" : "crawl";
  const reply = await api(
    "POST",
    `/admin/jobs/${kind}/${encodeURIComponent(text(form, "id"))}/retry`,
  );
  back("jobs", reply.ok, reply.ok ? 202 : reply.status, reply.ok ? undefined : reply.problem.code);
}

export async function resolveAlert(form: FormData) {
  const reply = await api("POST", `/admin/alerts/${Number(text(form, "id"))}/resolve`);
  back(
    "overview",
    reply.ok,
    reply.ok ? 204 : reply.status,
    reply.ok ? undefined : reply.problem.code,
  );
}

export async function setFlag(form: FormData) {
  const key = encodeURIComponent(text(form, "key"));
  const reply = await api("PUT", `/admin/flags/${key}`, {
    enabled: text(form, "enabled") === "true",
  });
  back("flags", reply.ok, reply.ok ? 200 : reply.status, reply.ok ? undefined : reply.problem.code);
}

export async function grantCredits(form: FormData) {
  const user = encodeURIComponent(text(form, "user"));
  const reply = await api("POST", `/admin/users/${user}/credits`, {
    credits: Number(text(form, "credits")),
    reason: text(form, "reason"),
    idempotency_key: text(form, "key"),
  });
  back("users", reply.ok, reply.ok ? 200 : reply.status, reply.ok ? undefined : reply.problem.code);
}
