"use client";

import { type ReactNode, useState } from "react";

import styles from "./queries.module.css";

/** A question's row. The answers open in a row of their own, across the whole table. */
export function OpenRow({
  question,
  cells,
  answers,
}: {
  question: string;
  cells: ReactNode;
  answers: ReactNode;
}) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <tr>
        <td>
          <button
            type="button"
            className={styles.open}
            aria-expanded={open}
            onClick={() => setOpen(!open)}
          >
            <span aria-hidden="true">{open ? "▾" : "▸"}</span>
            {question}
          </button>
        </td>
        {cells}
      </tr>
      {open && (
        <tr>
          <td colSpan={6} className={styles.opened}>
            {answers}
          </td>
        </tr>
      )}
    </>
  );
}
