import type { ReactNode } from "react";

import { SectionHead } from "@/components/section-head";
import styles from "./offsite.module.css";

export const failed = (
  <p className="note error">We could not load this section. Reload the page.</p>
);

export function Section(props: {
  id: string;
  title: string;
  sub: string;
  badge?: ReactNode;
  children: ReactNode;
}) {
  return (
    <details className="card" open data-section id={props.id}>
      <SectionHead title={props.title} badge={props.badge} sub={props.sub} />
      <div className={styles.body}>{props.children}</div>
    </details>
  );
}
