import type { Metadata } from "next";
import Link from "next/link";

import { DOCS, NO_GUARANTEE } from "@/lib/docs";

import styles from "../public.module.css";
import { DocsNav } from "./nav";

export const metadata: Metadata = {
  title: "Documentation · Kyro",
  description: "How Kyro measures AI visibility, what it writes for you, and what it never does.",
};

export default function DocsIndex() {
  return (
    <div className={styles.docs}>
      <DocsNav />
      <article className={styles.page}>
        <p className={styles.meta}>Documentation</p>
        <h1>How Kyro works, and how to get the most from it</h1>
        <p>
          Everything about what Kyro measures, what it writes for you, and what it will never do.
        </p>
        <ul>
          {DOCS.map((d) => (
            <li key={d.slug}>
              <Link href={`/docs/${d.slug}`}>{d.title}</Link> ({d.group})
            </li>
          ))}
        </ul>
        <p className={styles.statement}>{NO_GUARANTEE}</p>
      </article>
    </div>
  );
}
