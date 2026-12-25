import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { secondFactor } from "@/lib/second-factor";
import { sessionClient } from "@/lib/session";

import { CodeForm } from "../../code-form";

export const metadata: Metadata = { title: "Enter your code · Kyro" };

/** The second step of sign-in for accounts with two-factor sign-in (D-114). */
export default async function CodePage({ searchParams }: PageProps<"/login/code">) {
  const reset = (await searchParams).next === "reset";
  const { signedIn, owesCode } = await secondFactor(await sessionClient());
  if (!signedIn) redirect("/login");
  if (!owesCode) redirect(reset ? "/reset-password" : "/dashboard");
  return <CodeForm reset={reset} />;
}
