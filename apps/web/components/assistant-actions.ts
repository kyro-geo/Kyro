"use server";

import { api, type AssistantReply } from "@/lib/api";

export type Asked =
  | { ok: true; answer: string; link: AssistantReply["link"]; left: number | null }
  | { ok: false; message: string };

/** API-17. The API checks the brand, the plan's daily limit and the flag. */
export async function askAssistant(
  brand: string,
  module: string,
  message: string,
  earlier: string[],
): Promise<Asked> {
  const reply = await api<AssistantReply>(
    "POST",
    "/assistant",
    { brand_id: brand, module, message, earlier },
    15_000,
  );
  if (!reply.ok) return { ok: false, message: reply.problem.message };
  const { answer, link, left } = reply.data;
  return { ok: true, answer, link, left };
}
