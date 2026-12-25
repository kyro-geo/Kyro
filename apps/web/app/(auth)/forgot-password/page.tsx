import type { Metadata } from "next";

import { ForgotForm } from "../password-forms";

export const metadata: Metadata = { title: "Reset your password · Kyro" };

export default async function ForgotPasswordPage({ searchParams }: PageProps<"/forgot-password">) {
  const { notice } = await searchParams;
  return <ForgotForm expired={notice === "link"} />;
}
