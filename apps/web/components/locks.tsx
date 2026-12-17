import type { ReactNode } from "react";

import type { Lock } from "@/lib/locks";

/** The plan a locked thing needs, or a plain "not on your plan" when no plan has it. */
const needs = (lock: Lock) => (lock.name ? `Needs ${lock.name}` : "Not on your plan");

/** A button that cannot be used on this plan. It leads to the plans instead. */
export function LockedButton({ lock, children }: { lock: Lock; children: ReactNode }) {
  return (
    <a
      className="button"
      href="/settings?tab=billing"
      aria-label={`${typeof children === "string" ? children : "Locked"}. ${needs(lock)}.`}
    >
      <span aria-hidden="true">🔒 </span>
      {lock.name ?? children}
    </a>
  );
}

/** A card whose content this plan does not include: its title, why, and the way to unlock it. */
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
    <section className="card" aria-label={`${title}, locked`}>
      <div className="row">
        <h2>{title}</h2>
        <span className="tag push">
          <span aria-hidden="true">🔒 </span>
          {needs(lock)}
        </span>
      </div>
      <p className="muted">{children}</p>
      {lock.name && (
        <a className="button" href="/settings?tab=billing">
          See plans
        </a>
      )}
    </section>
  );
}

/** A whole screen this plan does not include. */
export function LockedPage({
  title,
  lock,
  children,
}: {
  title: string;
  lock: Lock;
  children: ReactNode;
}) {
  return (
    <section className="card" aria-labelledby="locked-title">
      <span className="tag">
        <span aria-hidden="true">🔒 </span>
        {needs(lock)}
      </span>
      <h1 id="locked-title">{title}</h1>
      <p className="muted">{children}</p>
      {lock.name && (
        <a className="button primary" href="/settings?tab=billing">
          See {lock.name}
        </a>
      )}
    </section>
  );
}
