import Link from "next/link";
import type { ReactNode } from "react";

import type { Lock } from "@/lib/locks";

import styles from "./locks.module.css";
import { Icon } from "./icon";

/** The plan a locked thing needs, or a plain "not on your plan" when no plan has it. */
const needs = (lock: Lock) => (lock.name ? `Needs ${lock.name}` : "Not on your plan");

/** A button that cannot be used on this plan. It leads to the plans instead. */
export function LockedButton({ lock, children }: { lock: Lock; children: ReactNode }) {
  return (
    <Link
      className="button"
      href="/settings?tab=billing"
      aria-label={`${typeof children === "string" ? children : "Locked"}. ${needs(lock)}.`}
    >
      <Icon name="lock" size={15} /> {lock.name ?? children}
    </Link>
  );
}

/** Rows that the server kept back on this plan (Free sees the top 3). */
export function MoreLocked({ count, one, many }: { count: number; one: string; many: string }) {
  return count > 0 ? (
    <p className="note info">
      <Icon name="lock" size={15} /> {count} more {count === 1 ? one : many} and drafting start on a
      paid plan. <Link href="/settings?tab=billing">See plans</Link>
    </p>
  ) : null;
}

/** The note at the top of a screen that is partly locked on this plan. */
export function LockNote({ lock, children }: { lock: Lock; children: ReactNode }) {
  return (
    <div className={`note info ${styles.note}`}>
      <Icon name="lock" size={15} />
      <span className={styles.text}>{children}</span>
      {lock.name && (
        <Link className={`button primary ${styles.small}`} href="/settings?tab=billing">
          See {lock.name}
        </Link>
      )}
    </div>
  );
}

/**
 * A card whose content this plan does not include: its title, why, and the way to unlock it. The
 * grey shapes behind the lock are decoration. They never show a made-up number (CLAUDE.md 2.3).
 */
export function LockedCard({
  title,
  lock,
  children,
}: {
  title: string;
  lock: Lock;
  children: ReactNode;
}) {
  return (
    <section className={`card ${styles.card}`} aria-label={`${title}, locked`}>
      <h2>{title}</h2>
      <p className="muted">{children}</p>
      <div className={styles.shapes} aria-hidden="true">
        <i />
        <i />
        <i />
      </div>
      <div className={styles.over}>
        <strong>
          <Icon name="lock" size={15} /> {lock.name ? `${lock.name} plan` : "Not on your plan"}
        </strong>
        {lock.name && (
          <Link className={`button primary ${styles.small}`} href="/settings?tab=billing">
            Upgrade
          </Link>
        )}
      </div>
    </section>
  );
}

/** A whole screen this plan does not include. */
export function LockedPage({
  title,
  lock,
  points = [],
  children,
}: {
  title: string;
  lock: Lock;
  /** What the screen gives, one line each. */
  points?: string[];
  children: ReactNode;
}) {
  return (
    <>
      <div>
        <h1>{title}</h1>
        <p className="muted">
          {lock.name ? `Available from the ${lock.name} plan` : "Not on your plan"}
        </p>
      </div>
      <section className={`card ${styles.page}`} aria-labelledby="locked-title">
        <div className={styles.sign} aria-hidden="true">
          <Icon name="lock" size={34} />
        </div>
        <h2 id="locked-title">
          {title} {lock.name ? `starts on the ${lock.name} plan` : "is not on your plan"}
        </h2>
        <p className={styles.why}>{children}</p>
        {points.length > 0 && (
          <ul>
            {points.map((point) => (
              <li key={point}>{point}</li>
            ))}
          </ul>
        )}
        <div className={`row ${styles.actions}`}>
          {lock.name && (
            <Link className="button primary" href="/settings?tab=billing">
              Compare plans
            </Link>
          )}
          <Link className="button" href="/dashboard">
            Back to dashboard
          </Link>
        </div>
      </section>
    </>
  );
}
