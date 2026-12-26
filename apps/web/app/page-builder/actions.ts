"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";

import { api, type PageBatch, type PagesJob, type PageTemplate } from "@/lib/api";

export type BuilderState = { error?: string; done?: string };

const id = (form: FormData, key: string) => encodeURIComponent(String(form.get(key) ?? ""));
const text = (form: FormData, key: string) => String(form.get(key) ?? "");
const PAGE = "/page-builder";

/** Creates the pattern's template, or opens the one it already has. Free: no model is called. */
export async function createTemplate(_: BuilderState, form: FormData): Promise<BuilderState> {
  const brand = id(form, "brand");
  const reply = await api<PageTemplate>("POST", `/brands/${brand}/page-builder/templates`, {
    pattern_key: text(form, "pattern"),
  });
  if (!reply.ok) return { error: reply.problem.message };
  redirect(`${PAGE}?template=${reply.data.id}#template-title`);
}

/** Saves the owner's template. The API checks every placeholder and the address pattern. */
export async function saveTemplate(_: BuilderState, form: FormData): Promise<BuilderState> {
  const headings = form.getAll("heading").map(String);
  const texts = form.getAll("text").map(String);
  const sections = headings
    .map((heading, i) => ({ heading: heading.trim(), text: (texts[i] ?? "").trim() }))
    .filter((s) => s.heading && s.text);
  const faq = form.get("faq") === "on";
  const reply = await api<PageTemplate>(
    "PUT",
    `/brands/${id(form, "brand")}/page-builder/templates/${id(form, "template")}`,
    {
      body: {
        title: text(form, "title"),
        facts_heading: text(form, "facts_heading"),
        sections,
        faq,
        faq_question: faq ? text(form, "faq_question") : "",
        meta_title: text(form, "meta_title"),
        hub_title: text(form, "hub_title"),
      },
      slug_pattern: text(form, "slug_pattern"),
      hub_path: text(form, "hub_path") || "/",
    },
  );
  if (!reply.ok) return { error: reply.problem.message };
  revalidatePath(PAGE);
  return { done: "Template saved." };
}

/** The rows, as CSV. Rows are checked at once and the pages checked for free before any credit. */
export async function createBatch(_: BuilderState, form: FormData): Promise<BuilderState> {
  const template = id(form, "template");
  const reply = await api<PageBatch>(
    "POST",
    `/brands/${id(form, "brand")}/page-builder/templates/${template}/batches`,
    { csv: text(form, "csv") },
  );
  if (!reply.ok) return { error: reply.problem.message };
  redirect(`${PAGE}?template=${template}&batch=${reply.data.id}#estimate-title`);
}

/** Reserves the credits of every page to write; only delivered pages are charged (BR-12). */
export async function generate(_: BuilderState, form: FormData): Promise<BuilderState> {
  const batch = id(form, "batch");
  const reply = await api<PagesJob>(
    "POST",
    `/brands/${id(form, "brand")}/page-builder/batches/${batch}/generate`,
    { idempotency_key: text(form, "key") },
  );
  if (!reply.ok) return { error: reply.problem.message };
  redirect(
    `${PAGE}?template=${id(form, "template")}&batch=${batch}&job=${reply.data.id}#estimate-title`,
  );
}

/** The owner confirms the pages are live: the pattern's task is Done, never Verified. */
export async function confirmApplied(_: BuilderState, form: FormData): Promise<BuilderState> {
  const reply = await api<unknown>(
    "POST",
    `/brands/${id(form, "brand")}/page-builder/templates/${id(form, "template")}/confirm-applied`,
  );
  if (!reply.ok) return { error: reply.problem.message };
  revalidatePath(PAGE);
  return { done: "Marked as done. Kyro keeps measuring the pattern's questions." };
}
