"use server";

import { revalidatePath } from "next/cache";

import { api, type Fact, type JsonLd } from "@/lib/api";

export type ImproveState = { error?: string; done?: string };

const id = (form: FormData, key: string) => encodeURIComponent(String(form.get(key) ?? ""));

async function send(path: string, body?: unknown, done?: string): Promise<ImproveState> {
  const reply = await api<unknown>("POST", path, body);
  if (!reply.ok) return { error: reply.problem.message };
  revalidatePath("/improve");
  return done ? { done } : {};
}

/** Stage 6: reserves 2 credits; they are charged only on delivery (BR-12). */
export async function rewrite(_: ImproveState, form: FormData): Promise<ImproveState> {
  const key = String(form.get("key") ?? "");
  return send(`/brands/${id(form, "brand")}/opt-tasks/${id(form, "task")}/generate`, {
    idempotency_key: key,
  });
}

export async function decide(_: ImproveState, form: FormData): Promise<ImproveState> {
  return send(`/brands/${id(form, "brand")}/edits/${id(form, "edit")}/decision`, {
    decision: form.get("decision") === "accepted" ? "accepted" : "rejected",
    confirm: form.get("confirm") === "yes",
  });
}

export async function makeChangeSet(_: ImproveState, form: FormData): Promise<ImproveState> {
  return send(`/brands/${id(form, "brand")}/opt-jobs/${id(form, "job")}/change-set`);
}

export async function markCopied(_: ImproveState, form: FormData): Promise<ImproveState> {
  const path = `/brands/${id(form, "brand")}/change-sets/${id(form, "change")}/copied`;
  return send(path, undefined, "Noted. We check your page after every crawl.");
}

export async function confirmApplied(_: ImproveState, form: FormData): Promise<ImproveState> {
  const path = `/brands/${id(form, "brand")}/change-sets/${id(form, "change")}/confirm-applied`;
  return send(path, undefined, "Marked Done.");
}

/** Opens a pull request on a kyro/ branch. Kyro never merges it (BR-15). */
export async function pullRequest(_: ImproveState, form: FormData): Promise<ImproveState> {
  const path = `/brands/${id(form, "brand")}/change-sets/${id(form, "change")}/pull-request`;
  const reply = await api<{ url: string }>("POST", path, { path: String(form.get("path") ?? "") });
  if (!reply.ok) return { error: reply.problem.message };
  revalidatePath("/improve");
  return { done: `Pull request opened: ${reply.data.url}` };
}

/** Adds a fact, or replaces one when `fact` is given (FR-4.12). */
export async function saveFact(_: ImproveState, form: FormData): Promise<ImproveState> {
  const url = String(form.get("url") ?? "").trim();
  const fact = id(form, "fact");
  const path = `/brands/${id(form, "brand")}/evidence`;
  const reply = await api<Fact>(fact ? "PATCH" : "POST", fact ? `${path}/${fact}` : path, {
    text: String(form.get("text") ?? ""),
    source: url ? "external" : "user",
    url: url || null,
  });
  if (!reply.ok) return { error: reply.problem.message };
  revalidatePath("/improve");
  revalidatePath("/blog-writer");
  return { done: fact ? "Saved." : "Added. The next rewrite can use it." };
}

export async function deleteFact(_: ImproveState, form: FormData): Promise<ImproveState> {
  const reply = await api<null>(
    "DELETE",
    `/brands/${id(form, "brand")}/evidence/${id(form, "fact")}`,
  );
  if (!reply.ok) return { error: reply.problem.message };
  revalidatePath("/blog-writer");
  revalidatePath("/improve");
  return {};
}

export type JsonLdState = { error?: string; block?: JsonLd };

/** FR-4.5: built in code from the stored page, the profile and the accepted FAQs. */
export async function buildJsonLd(_: JsonLdState, form: FormData): Promise<JsonLdState> {
  const questions = form.getAll("question").map(String);
  const answers = form.getAll("answer").map(String);
  const type = String(form.get("type") ?? "");
  const reply = await api<JsonLd>(
    "POST",
    `/brands/${id(form, "brand")}/pages/${id(form, "page")}/jsonld`,
    {
      type,
      faqs:
        type === "FAQPage"
          ? questions.map((question, i) => ({ question, answer: answers[i] ?? "" }))
          : [],
    },
  );
  return reply.ok ? { block: reply.data } : { error: reply.problem.message };
}
