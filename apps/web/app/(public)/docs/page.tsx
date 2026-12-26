import type { Metadata } from "next";
import Link from "next/link";

import { DOCS, NO_GUARANTEE } from "@/lib/docs";

import { TryIt } from "../blog/cards";
import styles from "../public.module.css";

export const metadata: Metadata = {
  title: "Documentation · Kyro",
  description: "How Kyro measures AI visibility, what it writes for you, and what it never does.",
};

export default function DocsIndex() {
  return (
    <div className={styles.docs}>
      <header className={styles.docsHead}>
        <p className={styles.over}>Documentation</p>
        <h1>How Kyro works, and how to get the most from it</h1>
        <p>
          Short guides to every screen. New here? Start with the{" "}
          <Link href="/docs/quick-start">Quick start</Link>.
        </p>
      </header>
      <article className={styles.page}>
        {[...new Set(DOCS.map((d) => d.group))].map((group) => (
          <section key={group} className={styles.topics} aria-label={group}>
            <h2>{group}</h2>
            <ul>
              {DOCS.filter((d) => d.group === group).map((d) => (
                <li key={d.slug}>
                  <Link href={`/docs/${d.slug}`}>
                    <strong>{d.title}</strong>
                    <span>{d.about}</span>
                  </Link>
                </li>
              ))}
            </ul>
          </section>
        ))}
        <TryIt title="Ready to try it on your site?" />
        <p className={styles.statement}>{NO_GUARANTEE}</p>
      </article>
    </div>
  );
}
