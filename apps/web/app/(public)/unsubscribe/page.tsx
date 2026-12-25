import type { Metadata } from "next";
import Link from "next/link";

import styles from "../public.module.css";
import { confirmUnsubscribe } from "./actions";

export const metadata: Metadata = {
  title: "Unsubscribe",
  robots: { index: false, follow: false },
  // The address may carry the signed token: never send it on to another site.
  referrer: "no-referrer",
};

type Shown = { title: string; text: string; error?: boolean };

const RESULTS: Record<
  | "weekly_email"
  | "pdf_report"
  | "alert_new_competitor_page"
  | "alert_real_change"
  | "alert_usage_limit"
  | "all"
  | "invalid"
  | "failed",
  Shown
> = {
  weekly_email: {
    title: "You are unsubscribed from the weekly email",
    text: "Kyro will not send you the weekly email again. Billing emails about payments still arrive while you are on a paid plan. You can turn the weekly email back on in Settings, Notifications.",
  },
  pdf_report: {
    title: "You are unsubscribed from the monthly report",
    text: "Kyro will not send you the monthly report email again. You can still open the report from your dashboard, and turn the email back on in Settings, Notifications.",
  },
  alert_new_competitor_page: {
    title: "You will not get new competitor page alerts",
    text: "Kyro will not email you when a competitor adds pages. The pages still appear on the Competitors page. You can turn the alert back on in Settings, Notifications.",
  },
  alert_real_change: {
    title: "You will not get score change alerts",
    text: "Kyro will not email you when a score moves beyond its noise band. The weekly email and the dashboard still show every change. You can turn the alert back on in Settings, Notifications.",
  },
  alert_usage_limit: {
    title: "You will not get usage alerts",
    text: "Kyro will not email you when you have used most of a monthly allowance. Settings, Usage still shows it. You can turn the alert back on in Settings, Notifications.",
  },
  all: {
    title: "You are unsubscribed from Kyro emails",
    text: "Kyro will not send you the weekly email, PDF reports or alerts again. Billing emails about payments still arrive while you are on a paid plan. You can turn emails back on in Settings, Notifications.",
  },
  invalid: {
    title: "This unsubscribe link is not valid",
    text: "The link may be cut short or changed. Open it again from the email, or sign in and turn emails off in Settings, Notifications.",
    error: true,
  },
  failed: {
    title: "Something went wrong",
    text: "Kyro could not save the change. Please try the link again in a few minutes.",
    error: true,
  },
};

/** FR-8.2, D-083: confirm before changing anything, because mail scanners open links on their own. */
export default async function UnsubscribePage({ searchParams }: PageProps<"/unsubscribe">) {
  const { token, result } = await searchParams;
  const shown =
    typeof result === "string" && Object.hasOwn(RESULTS, result)
      ? RESULTS[result as keyof typeof RESULTS]
      : undefined;
  return (
    <article className={styles.page}>
      {shown ? (
        <>
          <h1>{shown.title}</h1>
          <p
            className={shown.error ? "note error" : "note info"}
            role={shown.error ? "alert" : "status"}
          >
            {shown.text}
          </p>
          <p>
            <Link href="/settings?tab=notifications">Open Notifications settings</Link>
          </p>
        </>
      ) : typeof token === "string" && token ? (
        <>
          <h1>Unsubscribe from Kyro emails</h1>
          <p>Press the button to stop these emails. Nothing changes until you press it.</p>
          <form action={confirmUnsubscribe}>
            <input type="hidden" name="token" value={token} />
            <button type="submit" className="primary">
              Unsubscribe
            </button>
          </form>
        </>
      ) : (
        <>
          <h1>{RESULTS.invalid.title}</h1>
          <p className="note error" role="alert">
            {RESULTS.invalid.text}
          </p>
        </>
      )}
    </article>
  );
}
