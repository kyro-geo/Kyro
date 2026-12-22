import Link from "next/link";

import { DOCS } from "@/lib/docs";

import styles from "../public.module.css";

/** The Documentation sections (FR-9.5): Getting started, Measure, Improve, Account and Guides. */
export function DocsNav({ current }: { current?: string }) {
  const groups = [...new Set(DOCS.map((d) => d.group))];
  return (
    <nav className={styles.sidebar} aria-label="Documentation">
      {groups.map((group) => (
        <div key={group}>
          <h2>{group}</h2>
          <ul>
            {DOCS.filter((d) => d.group === group).map((d) => (
              <li key={d.slug}>
                <Link
                  href={`/docs/${d.slug}`}
                  aria-current={d.slug === current ? "page" : undefined}
                >
                  {d.title}
                </Link>
              </li>
            ))}
          </ul>
        </div>
      ))}
    </nav>
  );
}
