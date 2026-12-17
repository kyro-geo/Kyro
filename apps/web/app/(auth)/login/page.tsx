import type { Metadata } from "next";

import { enabledProviders } from "@/lib/sign-in-options";

import { AuthForm } from "../auth-form";

export const metadata: Metadata = { title: "Sign in · Kyro" };

export default async function LoginPage({ searchParams }: PageProps<"/login">) {
  const { notice } = await searchParams;
  return (
    <AuthForm
      mode="login"
      notice={typeof notice === "string" ? notice : undefined}
      providers={await enabledProviders()}
    />
  );
}
