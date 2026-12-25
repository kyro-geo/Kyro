import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { secondFactor } from "@/lib/second-factor";
import { sessionClient } from "@/lib/session";

import { ResetForm } from "../password-forms";

export const metadata: Metadata = { title: "Choose a new password · Kyro" };

/** Reached from the link in the reset email, which signs this browser in. */
export default async function ResetPasswordPage() {
  const { signedIn, owesCode } = await secondFactor(await sessionClient());
  if (!signedIn) redirect("/forgot-password?notice=link");
  // The email alone must not open an account with two-factor sign-in.
  if (owesCode) redirect("/login/code?next=reset");
  return <ResetForm />;
}
