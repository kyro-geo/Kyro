"use server";

import { redirect } from "next/navigation";

import { rememberBrand } from "@/app/brands/actions";
import { api, type Brand, type QuestionList } from "@/lib/api";

export type FormState = { error?: string; upgrade?: boolean };

const text = (form: FormData, name: string) => String(form.get(name) ?? "").trim();
const brandPath = (form: FormData) => `/brands/${encodeURIComponent(text(form, "brand"))}`;

export async function addWebsite(_: FormState, form: FormData): Promise<FormState> {
  const replaces = text(form, "replaces");
  const reply = await api<Brand>("POST", "/brands", {
    url: text(form, "url"),
    ...(replaces ? { replaces } : {}),
    human_proof: text(form, "human_proof") || null,
    accept_terms: form.get("terms") === "on",
  });
  if (!reply.ok) return { error: reply.problem.message, upgrade: reply.status === 402 };
  // The setup goes on with this brand, also on an account with several (FR-10.13).
  await rememberBrand(reply.data.id);
  redirect("/setup");
}

export async function scanAgain(_: FormState, form: FormData): Promise<FormState> {
  const reply = await api<Brand>("POST", `${brandPath(form)}/crawl`);
  if (!reply.ok) return { error: reply.problem.message };
  redirect("/setup");
}

export async function saveProfile(_: FormState, form: FormData): Promise<FormState> {
  const reply = await api<Brand>("PUT", `${brandPath(form)}/profile`, {
    name: text(form, "name"),
    category: text(form, "category"),
    city: text(form, "city") || null,
    country: text(form, "country") || null,
    aliases: text(form, "aliases")
      .split(",")
      .map((alias) => alias.trim())
      .filter(Boolean),
  });
  if (!reply.ok) return { error: reply.problem.message };
  redirect("/setup?step=questions");
}

export async function saveQuestions(_: FormState, form: FormData): Promise<FormState> {
  const questions = form
    .getAll("question")
    .map((question) => String(question).trim())
    .filter(Boolean);
  if (!questions.length) return { error: "Keep at least one question." };
  const saved = await api<QuestionList>("PUT", `${brandPath(form)}/prompts`, { questions });
  if (!saved.ok) return { error: saved.problem.message };
  if (saved.data.can_measure) {
    const started = await api<Brand>("POST", `${brandPath(form)}/measure`);
    if (!started.ok) return { error: started.problem.message };
  }
  redirect("/dashboard");
}

export async function askAgain(_: FormState, form: FormData): Promise<FormState> {
  const reply = await api<Brand>("POST", `${brandPath(form)}/measure`);
  if (!reply.ok) return { error: reply.problem.message };
  redirect("/dashboard");
}
