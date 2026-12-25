import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { accessToken } from "@/lib/session";

import { ResetForm } from "../password-forms";

export const metadata: Metadata = { title: "Choose a new password · Kyro" };

/** Reached from the link in the reset email, which signs this browser in. */
export default async function ResetPasswordPage() {
  if (!(await accessToken())) redirect("/forgot-password?notice=link");
  return <ResetForm />;
}
