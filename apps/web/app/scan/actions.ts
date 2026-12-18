"use server";

import { revalidatePath } from "next/cache";

import { api, type Brand } from "@/lib/api";

export type ScanState = { error?: string };

export async function scanAgain(_: ScanState, form: FormData): Promise<ScanState> {
  const brand = encodeURIComponent(String(form.get("brand") ?? ""));
  const reply = await api<Brand>("POST", `/brands/${brand}/crawl`);
  if (!reply.ok) return { error: reply.problem.message };
  revalidatePath("/scan");
  return {};
}
