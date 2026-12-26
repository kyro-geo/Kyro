import type { Metadata } from "next";

import { planChoice } from "@/lib/plan-choice";

import { AuthForm } from "../auth-form";

export const metadata: Metadata = { title: "Sign in · Kyro" };

export default async function LoginPage({ searchParams }: PageProps<"/login">) {
  const params = await searchParams;
  const { notice } = params;
  return (
    <AuthForm
      mode="login"
      notice={typeof notice === "string" ? notice : undefined}
      choice={planChoice((name) => params[name])}
    />
  );
}
