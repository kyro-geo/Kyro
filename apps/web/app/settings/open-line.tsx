"use client";

import { type ReactNode, useId, useState } from "react";

import styles from "./settings.module.css";

/** A row whose button opens what it needs below it, such as a form or a confirmation. */
export function OpenLine({
  title,
  detail,
  label,
  danger = false,
  before,
  children,
}: {
  title: string;
  detail: ReactNode;
  label: string;
  danger?: boolean;
  before?: ReactNode;
  children: ReactNode;
}) {
  const [open, setOpen] = useState(false);
  const panel = useId();
  return (
    <div className={styles.line}>
      <div>
        <strong>{title}</strong>
        <div className="muted">{detail}</div>
      </div>
      {before}
      <button
        type="button"
        className={danger ? "button danger" : "button"}
        aria-expanded={open}
        aria-controls={panel}
        onClick={() => setOpen(!open)}
      >
        {label}
      </button>
      {open && (
        <div id={panel} className={styles.panel}>
          {children}
        </div>
      )}
    </div>
  );
}
