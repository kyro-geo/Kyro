import type { Metadata } from "next";

import { planChoice } from "@/lib/plan-choice";
import { siteHint } from "@/lib/site-hint";
import { humanCheckOff, turnstileSiteKey } from "@/lib/turnstile";

import { AuthForm } from "../auth-form";

export const metadata: Metadata = { title: "Create account · Kyro" };

export default async function SignUpPage({ searchParams }: PageProps<"/signup">) {
  const params = await searchParams;
  return (
    <AuthForm
      mode="signup"
      site={siteHint(params.site)}
      choice={planChoice((name) => params[name])}
      siteKey={turnstileSiteKey()}
      unchecked={humanCheckOff()}
    />
  );
}
