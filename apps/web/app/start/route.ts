import { redirect } from "next/navigation";
import type { NextRequest } from "next/server";

import { startCheckout } from "@/app/settings/actions";
import { planChoice, planQuery } from "@/lib/plan-choice";
import { accessToken } from "@/lib/session";

/**
 * A plan chosen on the public site (D-134). Without a login: sign-up, which brings the person back
 * here. With one: a paid plan goes to its payment page, and Free to setup. The plan is active only
 * after the payment. Opening the payment page charges nothing.
 */
export async function GET(request: NextRequest): Promise<never> {
  const params = request.nextUrl.searchParams;
  const choice = planChoice((name) => params.get(name));
  if (!(await accessToken())) redirect(choice ? `/signup?${planQuery(choice)}` : "/signup");
  if (!choice) redirect("/setup");
  const form = new FormData();
  for (const [name, value] of Object.entries(choice)) form.set(name, value);
  await startCheckout(form);
  redirect("/settings?tab=billing");
}
