import type { Metadata } from "next";
import Link from "next/link";
import { connection } from "next/server";

import { getReadiness } from "@/lib/api";

import styles from "./page.module.css";
import { ServiceStatus } from "./service-status";

export const metadata: Metadata = { title: "Service status · Kyro" };

/** Whether the web app reaches the API, the database and the job queue (used by the smoke test). */
export default async function StatusPage() {
  await connection();
  const readiness = await getReadiness();
  return (
    <main className={styles.main}>
      <h1>Service status</h1>
      <p className="muted">
        Whether the web app reaches Kyro&apos;s services right now. <Link href="/">Home</Link>
      </p>
      <section className="card">
        <h2>Services</h2>
        <ServiceStatus readiness={readiness} />
      </section>
    </main>
  );
}
