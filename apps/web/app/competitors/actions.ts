"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";

import { api } from "@/lib/api";

/** The chosen topic opens on its page, which says that nothing was spent. */
function open(target: string): never {
  const [path = "/", hash] = target.split("#");
  redirect(`${path}${path.includes("?") ? "&" : "?"}notice=opened${hash ? `#${hash}` : ""}`);
}

export type ActionState = { error?: string; done?: string; upgrade?: boolean };

const text = (form: FormData, name: string) => String(form.get(name) ?? "").trim();
const brandPath = (form: FormData) => `/brands/${encodeURIComponent(text(form, "brand"))}`;

/** FR-3.1: a typed competitor, or an accepted suggestion with its website. */
export async function addCompetitor(_: ActionState, form: FormData): Promise<ActionState> {
  const reply = await api<unknown>("POST", `${brandPath(form)}/competitors`, {
    name: text(form, "name"),
    url: text(form, "url"),
    source: text(form, "source") === "suggested" ? "suggested" : "user",
  });
  // FR-10.4: at the plan limit the refusal comes with the upgrade path.
  if (!reply.ok)
    return { error: reply.problem.message, upgrade: reply.problem.code === "competitor_limit" };
  revalidatePath("/setup");
  revalidatePath("/competitors");
  return { done: "Added. Kyro is reading its site and counting it in your stored answers." };
}

export async function removeCompetitor(_: ActionState, form: FormData): Promise<ActionState> {
  const id = encodeURIComponent(text(form, "competitor"));
  const reply = await api<null>("DELETE", `${brandPath(form)}/competitors/${id}`);
  if (!reply.ok) return { error: reply.problem.message };
  revalidatePath("/setup");
  revalidatePath("/competitors");
  return {};
}

export async function rejectSuggestion(_: ActionState, form: FormData): Promise<ActionState> {
  const reply = await api<null>("POST", `${brandPath(form)}/competitor-suggestions/reject`, {
    name: text(form, "name"),
  });
  if (!reply.ok) return { error: reply.problem.message };
  revalidatePath("/setup");
  revalidatePath("/competitors");
  return {};
}

/** FR-3.9, BR-44: two a day per section. */
export async function refreshSection(_: ActionState, form: FormData): Promise<ActionState> {
  const reply = await api<null>("POST", `${brandPath(form)}/competitors/refresh`, {
    section: text(form, "section"),
    // Made when the page was shown: pressing again after a lost reply counts once.
    idempotency_key: text(form, "key"),
  });
  if (!reply.ok) return { error: reply.problem.message };
  revalidatePath("/competitors");
  return { done: "Refreshing. New numbers appear here in a minute." };
}

/** FR-3.8: a topic gap goes to Blog Writer, pre-filled. */
export async function optimizeGap(_: ActionState, form: FormData): Promise<ActionState> {
  const gap = encodeURIComponent(text(form, "gap"));
  const reply = await api<{ target: string }>(
    "POST",
    `${brandPath(form)}/topic-gaps/${gap}/optimize`,
  );
  if (!reply.ok) return { error: reply.problem.message };
  revalidatePath("/competitors");
  open(reply.data.target);
}

/** BR-34: Open, In progress, Done. Only a later measurement sets Verified. */
export async function setTaskStatus(_: ActionState, form: FormData): Promise<ActionState> {
  const task = encodeURIComponent(text(form, "task"));
  const reply = await api<null>("PATCH", `${brandPath(form)}/tasks/${task}`, {
    status: text(form, "status"),
  });
  if (!reply.ok) return { error: reply.problem.message };
  revalidatePath("/competitors");
  return {};
}

/** "Cover this topic": a new competitor page goes to Blog Writer, pre-filled. */
export async function coverPage(_: ActionState, form: FormData): Promise<ActionState> {
  const reply = await api<{ target: string }>(
    "POST",
    `${brandPath(form)}/new-competitor-pages/cover`,
    { url: text(form, "url") },
  );
  if (!reply.ok) return { error: reply.problem.message };
  revalidatePath("/competitors");
  open(reply.data.target);
}

/** FR-3.8: a keyword row goes to Blog Writer or Improve Pages, pre-filled. */
export async function optimizeKeyword(_: ActionState, form: FormData): Promise<ActionState> {
  const reply = await api<{ target: string }>("POST", `${brandPath(form)}/keywords/optimize`, {
    kind: text(form, "kind"),
    keyword: text(form, "keyword"),
  });
  if (!reply.ok) return { error: reply.problem.message };
  revalidatePath("/competitors");
  open(reply.data.target);
}
