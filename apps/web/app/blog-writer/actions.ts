"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";

import { api, type ArticleCopy, type ArticleDraft, type ArticleJob } from "@/lib/api";

export type BlogState = { error?: string; done?: string; copy?: ArticleCopy; version?: number };

const id = (form: FormData, key: string) => encodeURIComponent(String(form.get(key) ?? ""));
const text = (form: FormData, key: string) => String(form.get(key) ?? "");
const list = (form: FormData, key: string) => form.getAll(key).map(String).filter(Boolean);
const PAGE = "/blog-writer";

async function send(path: string, body: unknown, done: string): Promise<BlogState> {
  const reply = await api<unknown>("POST", path, body);
  if (!reply.ok) return { error: reply.problem.message };
  revalidatePath(PAGE);
  return { done };
}

/** Reserves the article's credits; they are charged only when it is delivered (BR-12). */
export async function generate(_: BlogState, form: FormData): Promise<BlogState> {
  const brand = id(form, "brand");
  const task = id(form, "task");
  const facts = form
    .getAll("facts")
    .map(String)
    .join("\n")
    .split("\n")
    .map((line) => line.trim())
    .filter((line) => line.length >= 3)
    .slice(0, 5);
  const reply = await api<ArticleJob>("POST", `/brands/${brand}/blog/topics/${task}/generate`, {
    idempotency_key: text(form, "key"),
    format: text(form, "format") || "how_to",
    language: text(form, "language") || "en",
    city: text(form, "city") || null,
    prompt_ids: list(form, "prompt"),
    facts_first: facts,
    allow_external: form.get("external") === "on",
    refresh: form.get("refresh") === "yes",
  });
  if (!reply.ok) return { error: reply.problem.message };
  redirect(`${PAGE}?topic=${task}&job=${reply.data.id}#create-card`);
}

/** Write my own: free; Kyro never rewrites the owner's text (FR-5.5). Made at the first words, so
 * opening the editor and leaving it stores nothing. */
export async function startOwn(
  brand: string,
  topic: string,
  language: "en" | "ur",
): Promise<BlogState & { id?: string }> {
  const reply = await api<ArticleDraft>(
    "POST",
    `/brands/${encodeURIComponent(brand)}/blog/drafts`,
    {
      task_id: null,
      topic,
      language,
      format: "guide",
      prompt_ids: [],
    },
  );
  if (!reply.ok) return { error: reply.problem.message };
  return { id: reply.data.id, version: reply.data.version };
}

/** Autosave: a new version each time; a stale editor gets the API's 409 and reloads. */
export async function save(
  brand: string,
  draft: string,
  value: { title: string; body: string; seo: Record<string, string>; base_version: number },
): Promise<BlogState> {
  const reply = await api<ArticleDraft>(
    "PUT",
    `/brands/${encodeURIComponent(brand)}/blog/drafts/${encodeURIComponent(draft)}`,
    value,
  );
  if (!reply.ok) return { error: reply.problem.message };
  return { done: "Saved.", version: reply.data.version };
}

export async function restore(_: BlogState, form: FormData): Promise<BlogState> {
  const path = `/brands/${id(form, "brand")}/blog/drafts/${id(form, "draft")}/restore`;
  return send(path, { version: Number(form.get("version")) }, "Restored as a new version.");
}

export async function discard(_: BlogState, form: FormData): Promise<BlogState> {
  const path = `/brands/${id(form, "brand")}/blog/drafts/${id(form, "draft")}/discard`;
  const reply = await api<{ refunded: boolean }>("POST", path);
  if (!reply.ok) return { error: reply.problem.message };
  revalidatePath(PAGE);
  redirect(`${PAGE}?notice=${reply.data.refunded ? "refunded" : "discarded"}`);
}

/** 1 credit, charged only when the title and description pass the fact guard. */
export async function suggestMetadata(_: BlogState, form: FormData): Promise<BlogState> {
  const path = `/brands/${id(form, "brand")}/blog/drafts/${id(form, "draft")}/metadata`;
  const reply = await api<{ left_out: string[] | null }>("POST", path, {
    idempotency_key: text(form, "key"),
  });
  if (!reply.ok) return { error: reply.problem.message };
  revalidatePath(PAGE);
  const left = reply.data.left_out ?? [];
  return {
    done: left.length
      ? `Suggested. Kept your own text for: ${left.join(", ")}.`
      : "Suggested and saved as a new version.",
  };
}

/** The text to copy; Kyro records the copy and then watches for the live page. */
export async function copyArticle(_: BlogState, form: FormData): Promise<BlogState> {
  const path = `/brands/${id(form, "brand")}/blog/drafts/${id(form, "draft")}/copy`;
  const reply = await api<ArticleCopy>("POST", path);
  if (!reply.ok) return { error: reply.problem.message };
  revalidatePath(PAGE);
  return { copy: reply.data };
}

/** A pull request that adds only the article file. Kyro never merges it (BR-14). */
export async function pullRequest(_: BlogState, form: FormData): Promise<BlogState> {
  const path = `/brands/${id(form, "brand")}/blog/drafts/${id(form, "draft")}/pull-request`;
  const file = text(form, "path").trim();
  const reply = await api<{ url: string }>("POST", path, { path: file || null });
  if (!reply.ok) return { error: reply.problem.message };
  revalidatePath(PAGE);
  return { done: `Pull request opened: ${reply.data.url}` };
}

export async function liveUrl(_: BlogState, form: FormData): Promise<BlogState> {
  const path = `/brands/${id(form, "brand")}/blog/drafts/${id(form, "draft")}/live-url`;
  return send(path, { url: text(form, "url") }, "Found on your page.");
}

export async function confirmPublished(_: BlogState, form: FormData): Promise<BlogState> {
  const path = `/brands/${id(form, "brand")}/blog/drafts/${id(form, "draft")}/confirm-published`;
  return send(path, undefined, "Marked Done.");
}
