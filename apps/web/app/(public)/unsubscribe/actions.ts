"use server";

import { redirect } from "next/navigation";

import { unsubscribe } from "@/lib/api";

/** The confirm button on the unsubscribe page. The token stays out of the address after this. */
export async function confirmUnsubscribe(form: FormData): Promise<void> {
  const token = form.get("token");
  const result = typeof token === "string" ? await unsubscribe(token) : "invalid";
  redirect(`/unsubscribe?result=${result}`);
}
