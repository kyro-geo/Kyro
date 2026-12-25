"use server";

import { revalidatePath } from "next/cache";

import { api, type SupportTicket } from "@/lib/api";

export type ActionState = { error?: string; done?: string };

const text = (form: FormData, name: string) => String(form.get(name) ?? "").trim();
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export async function askTeam(_: ActionState, form: FormData): Promise<ActionState> {
  const brand = text(form, "brand");
  const reply = await api<SupportTicket>("POST", "/support/tickets", {
    question: text(form, "question"),
    brand_id: UUID.test(brand) ? brand : null,
  });
  if (!reply.ok) return { error: reply.problem.message };
  revalidatePath("/help");
  return { done: "Sent to the Kyro team. The answer appears on this page." };
}

export async function writeBack(_: ActionState, form: FormData): Promise<ActionState> {
  const id = text(form, "ticket");
  if (!UUID.test(id)) return { error: "We can't find this question." };
  const reply = await api<SupportTicket>("POST", `/support/tickets/${id}/messages`, {
    body: text(form, "body"),
  });
  if (!reply.ok) return { error: reply.problem.message };
  revalidatePath("/help");
  return { done: "Sent." };
}
