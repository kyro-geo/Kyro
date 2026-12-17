import type { Metadata } from "next";

import { enabledProviders } from "@/lib/sign-in-options";

import { AuthForm } from "../auth-form";

export const metadata: Metadata = { title: "Create account · Kyro" };

export default async function SignUpPage() {
  return <AuthForm mode="signup" providers={await enabledProviders()} />;
}
