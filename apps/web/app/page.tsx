import Link from "next/link";
import { connection } from "next/server";

import { getReadiness } from "@/lib/api";

import styles from "./page.module.css";
import { ServiceStatus } from "./service-status";

/** Development page. The public site replaces it in Phase 9. */
export default async function Home() {
  await connection();
  const readiness = await getReadiness();
  return (
    <main className={styles.main}>
      <h1>Kyro</h1>
      <p>
        Kyro is in development. It will measure how often AI assistants name a business, explain
        why, and help the owner improve it.
      </p>
      <p>
        <Link href="/signup">Create account</Link> or <Link href="/login">sign in</Link>.
      </p>
      <section className={styles.card}>
        <h2>Services</h2>
        <ServiceStatus readiness={readiness} />
      </section>
    </main>
  );
}
