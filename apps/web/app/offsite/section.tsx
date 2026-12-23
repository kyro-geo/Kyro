import type { ReactNode } from "react";

import styles from "./offsite.module.css";

export const STATUS: Record<string, string> = {
  open: "Open",
  in_progress: "In progress",
  done: "Done",
  verified: "Verified",
};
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
      <summary className={styles.summary}>
        <h2>{props.title}</h2>
        {props.badge !== undefined && <span className="tag">{props.badge}</span>}
        <span className="muted">{props.sub}</span>
      </summary>
      <div className={styles.body}>{props.children}</div>
    </details>
  );
}
