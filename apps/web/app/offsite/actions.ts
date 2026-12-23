"use server";

import { revalidatePath } from "next/cache";

import { api } from "@/lib/api";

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
