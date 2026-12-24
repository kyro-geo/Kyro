import type { ReactNode } from "react";

import styles from "./section-head.module.css";

/** The heading of a section that folds: title, count, what it shows, and Collapse or Expand. */
export function SectionHead({
  title,
  badge,
  sub,
}: {
  title: string;
  badge?: ReactNode;
  sub: string;
}) {
  return (
    <summary className={styles.head}>
      <h2>{title}</h2>
      {badge !== undefined && <span className="tag">{badge}</span>}
      <span className="muted">{sub}</span>
      <span className={styles.fold} aria-hidden="true" />
    </summary>
  );
}
