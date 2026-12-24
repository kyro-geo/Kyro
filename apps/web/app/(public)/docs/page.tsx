import type { Metadata } from "next";
import Link from "next/link";

import { DOCS, NO_GUARANTEE } from "@/lib/docs";

import { TryIt } from "../blog/cards";
import styles from "../public.module.css";
import { DocsNav } from "./nav";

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
          Everything about what Kyro measures, what it writes for you, and what it will never do.
        </p>
      </header>
      <DocsNav />
      <article className={styles.page}>
        <h2>All pages</h2>
        <ul>
          {DOCS.map((d) => (
            <li key={d.slug}>
              <Link href={`/docs/${d.slug}`}>{d.title}</Link> ({d.group})
            </li>
          ))}
        </ul>
        <TryIt title="Ready to try it on your site?" />
        <p className={styles.statement}>{NO_GUARANTEE}</p>
      </article>
    </div>
  );
}
