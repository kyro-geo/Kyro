import type { Metadata } from "next";

import { AuthForm } from "../auth-form";

export const metadata: Metadata = { title: "Sign in · Kyro" };

export default async function LoginPage({ searchParams }: PageProps<"/login">) {
  const { notice } = await searchParams;
  return <AuthForm mode="login" notice={typeof notice === "string" ? notice : undefined} />;
}
