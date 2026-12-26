import type { Metadata } from "next";

import { siteHint } from "@/lib/site-hint";
import { humanCheckOff, turnstileSiteKey } from "@/lib/turnstile";

import { AuthForm } from "../auth-form";

export const metadata: Metadata = { title: "Create account · Kyro" };

export default async function SignUpPage({ searchParams }: PageProps<"/signup">) {
  const { site } = await searchParams;
  return (
    <AuthForm
      mode="signup"
      site={siteHint(site)}
      siteKey={turnstileSiteKey()}
      unchecked={humanCheckOff()}
    />
  );
}
