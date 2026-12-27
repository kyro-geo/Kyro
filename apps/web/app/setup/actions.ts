"use server";

import { redirect } from "next/navigation";

import { rememberBrand } from "@/app/brands/actions";
import { api, type Brand, type QuestionList } from "@/lib/api";

export type FormState = { error?: string; upgrade?: boolean };

const text = (form: FormData, name: string) => String(form.get(name) ?? "").trim();
const names = (form: FormData, name: string) =>
  text(form, name)
    .split(",")
    .map((one) => one.trim())
    .filter(Boolean);
const brandPath = (form: FormData) => `/brands/${encodeURIComponent(text(form, "brand"))}`;

export async function addWebsite(_: FormState, form: FormData): Promise<FormState> {
  const replaces = text(form, "replaces");
  const reply = await api<Brand>("POST", "/brands", {
    url: text(form, "url"),
    ...(replaces ? { replaces } : {}),
    human_proof: text(form, "human_proof") || null,
    accept_terms: form.get("terms") === "on",
    details: {
      name: text(form, "name") || null,
      city: text(form, "city") || null,
      country: text(form, "country") || null,
      services: names(form, "services"),
      customers: text(form, "customers") || null,
      founded_year: text(form, "founded_year") ? Number(text(form, "founded_year")) : null,
      known_competitors: names(form, "known_competitors"),
    },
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
    aliases: names(form, "aliases"),
    services: names(form, "services"),
  });
  if (!reply.ok) return { error: reply.problem.message };
  redirect("/setup?step=questions");
}

export async function saveQuestions(_: FormState, form: FormData): Promise<FormState> {
  // The boxes of the chosen questions only, each with its topic.
  const topics = form.getAll("topic").map(String);
  const questions = form
    .getAll("question")
    .map((question, index) => ({ text: String(question).trim(), topic: topics[index] || null }))
    .filter((question) => question.text);
  if (!questions.length) return { error: "Choose at least one question." };
  const saved = await api<QuestionList>("PUT", `${brandPath(form)}/prompts`, { questions });
  if (!saved.ok) return { error: saved.problem.message, upgrade: saved.status === 402 };
  return measure(form, saved.data);
}

/** Free: nothing to save, because the recommended questions are asked as they are. */
export async function startAnalysis(_: FormState, form: FormData): Promise<FormState> {
  const list = await api<QuestionList>("GET", `${brandPath(form)}/prompts`);
  if (!list.ok) return { error: list.problem.message };
  return measure(form, list.data);
}

async function measure(form: FormData, list: QuestionList): Promise<FormState> {
  if (list.can_measure) {
    const started = await api<Brand>("POST", `${brandPath(form)}/measure`);
    if (!started.ok) return { error: started.problem.message };
    redirect("/setup");
  }
  redirect("/setup?step=connections");
}

/** The last step (FR-2.14). */
export async function finishSetup(_: FormState, form: FormData): Promise<FormState> {
  const reply = await api<Brand>("POST", `${brandPath(form)}/setup/finish`);
  if (!reply.ok) return { error: reply.problem.message };
  redirect("/dashboard");
}

export async function askAgain(_: FormState, form: FormData): Promise<FormState> {
  const reply = await api<Brand>("POST", `${brandPath(form)}/measure`);
  if (!reply.ok) return { error: reply.problem.message };
  redirect(form.has("setup") ? "/setup" : "/dashboard");
}
