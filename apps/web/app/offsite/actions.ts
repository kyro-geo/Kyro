"use server";

import { revalidatePath } from "next/cache";

import { api, type OffsiteDraft } from "@/lib/api";

export type ActionState = { error?: string; done?: string; upgrade?: boolean };

const text = (form: FormData, name: string) => String(form.get(name) ?? "").trim();
const brandPath = (form: FormData) => `/brands/${encodeURIComponent(text(form, "brand"))}`;

/** FR-7.1, UC-29: the owner says they submitted or were listed. Kyro submits nothing (BR-38). */
export async function setGapStatus(_: ActionState, form: FormData): Promise<ActionState> {
  const source = encodeURIComponent(text(form, "source"));
  const reply = await api<unknown>("PUT", `${brandPath(form)}/offsite/gaps/${source}/status`, {
    status: text(form, "status"),
  });
  if (!reply.ok) return { error: reply.problem.message };
  revalidatePath("/offsite");
  return {};
}

/** FR-7.8: the owner says they posted; the comment link is theirs. Kyro never posts (BR-38). */
export async function setThreadStatus(_: ActionState, form: FormData): Promise<ActionState> {
  const reply = await api<unknown>("PUT", `${brandPath(form)}/offsite/reddit/status`, {
    thread: text(form, "thread"),
    status: text(form, "status"),
    comment_url: text(form, "comment_url"),
  });
  if (!reply.ok) return { error: reply.problem.message };
  revalidatePath("/offsite");
  return {};
}

/** FR-7.2: the owner's status for a review platform. Kyro asks no one (BR-38). */
export async function setReviewStatus(_: ActionState, form: FormData): Promise<ActionState> {
  const platform = encodeURIComponent(text(form, "platform"));
  const reply = await api<unknown>("PUT", `${brandPath(form)}/offsite/reviews/${platform}/status`, {
    status: text(form, "status"),
  });
  if (!reply.ok) return { error: reply.problem.message };
  revalidatePath("/offsite");
  return {};
}

export type DraftState = { draft?: OffsiteDraft; error?: string; upgrade?: boolean };

/** FR-7.4, API-37: one draft, counted against the plan's monthly drafts; no credit. */
export async function createDraft(
  brand: string,
  section: "gap" | "thread" | "review",
  target: string,
  language = "en",
  paste = "",
): Promise<DraftState> {
  const reply = await api<OffsiteDraft>(
    "POST",
    `/brands/${encodeURIComponent(brand)}/offsite/drafts`,
    {
      section,
      target,
      language,
      paste,
    },
  );
  if (!reply.ok) return { error: reply.problem.message, upgrade: reply.status === 402 };
  return { draft: reply.data };
}

/** The owner's edit, checked again for free. */
export async function editDraft(brand: string, id: string, body: string): Promise<DraftState> {
  const reply = await api<OffsiteDraft>(
    "PUT",
    `/brands/${encodeURIComponent(brand)}/offsite/drafts/${encodeURIComponent(id)}`,
    { body },
  );
  if (!reply.ok) return { error: reply.problem.message };
  return { draft: reply.data };
}

/** FR-7.9, BR-44: re-reads stored data. No probe runs and nothing is counted. */
export async function refreshOffsite(): Promise<void> {
  revalidatePath("/offsite");
}
