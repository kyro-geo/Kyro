import type { ReactNode } from "react";

import styles from "./public.module.css";

/** Placeholders the team fills in after the legal review (Q-004, Q-010). Never invent them. */
export const COMPANY = "[COMPANY LEGAL NAME]";
export const ADDRESS = "[REGISTERED ADDRESS]";
export const CONTACT = "[CONTACT EMAIL]";

/** A legal draft: plain words that describe what the code does, marked for the team's review. */
export function LegalPage({
  title,
  updated,
  children,
}: {
  title: string;
  updated: string;
  children: ReactNode;
}) {
  return (
    <article className={styles.page}>
      <h1>{title}</h1>
      <p className={styles.meta}>Last updated {updated}</p>
      <div className={styles.draft} role="note">
        <p>
          <strong>Draft: to be reviewed by the team.</strong> This page has not had a legal review
          yet. Kyro is not open to paying customers, and payments run in test mode only. Text in
          square brackets is filled in once the company is registered.
        </p>
      </div>
      {children}
    </article>
  );
}
