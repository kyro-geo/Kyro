"use server";

import { revalidatePath } from "next/cache";

import { api, type TestedQuery } from "@/lib/api";

export type ActionState = { error?: string; done?: string };

const text = (form: FormData, name: string) => String(form.get(name) ?? "").trim();
const brandPath = (form: FormData) => `/brands/${encodeURIComponent(text(form, "brand"))}`;

export async function pinQuestion(_: ActionState, form: FormData): Promise<ActionState> {
  const prompt = encodeURIComponent(text(form, "prompt"));
  const reply = await api<null>("PUT", `${brandPath(form)}/prompts/${prompt}/pin`, {
    pinned: text(form, "pinned") === "true",
  });
  if (!reply.ok) return { error: reply.problem.message };
  revalidatePath("/queries");
  return {};
}

export async function spotCheck(_: ActionState, form: FormData): Promise<ActionState> {
  const reply = await api<unknown>("POST", `${brandPath(form)}/spot-checks`, {
    prompt_ids: form.getAll("prompt").map(String),
    // Made when the page was shown: pressing again after a lost reply counts once.
    idempotency_key: text(form, "key"),
  });
  if (!reply.ok) return { error: reply.problem.message };
  revalidatePath("/queries");
  return { done: "Spot-check started. Answers appear below in a minute or two." };
}

/** "Test new query" (FR-2.12, D-118): asked now as one spot-check, tracked from next week. */
export async function testNewQuery(_: ActionState, form: FormData): Promise<ActionState> {
  const reply = await api<TestedQuery>("POST", `${brandPath(form)}/prompts/test`, {
    text: text(form, "text"),
    idempotency_key: text(form, "key"),
  });
  if (!reply.ok) return { error: reply.problem.message };
  revalidatePath("/queries");
  return {
    done: reply.data.tracked
      ? "Asked. The answers appear below in a minute or two. Weekly tracking starts next week."
      : "Asked once. The answers appear below in a minute or two. Your plan has no room to track it weekly, so it is paused.",
  };
}
