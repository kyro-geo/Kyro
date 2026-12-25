import type { Metadata } from "next";

import { enabledProviders } from "@/lib/sign-in-options";
import { siteHint } from "@/lib/site-hint";
import { turnstileSiteKey } from "@/lib/turnstile";

import { AuthForm } from "../auth-form";

export const metadata: Metadata = { title: "Create account · Kyro" };

export default async function SignUpPage({ searchParams }: PageProps<"/signup">) {
  const { site } = await searchParams;
  return (
    <AuthForm
      mode="signup"
      providers={await enabledProviders()}
      site={siteHint(site)}
      siteKey={turnstileSiteKey()}
    />
  );
}
