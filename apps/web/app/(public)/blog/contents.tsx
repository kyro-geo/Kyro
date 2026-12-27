"use client";

import { useEffect, useState } from "react";

import styles from "../public.module.css";

/** The headings of an article as links. The one being read is marked while you scroll. */
export function Contents({ headings }: { headings: { id: string; text: string }[] }) {
  const [current, setCurrent] = useState<string>();
  useEffect(() => {
    const mark = () => {
      // The last heading that has passed the upper part of the window.
      const passed = headings.filter(
        ({ id }) => (document.getElementById(id)?.getBoundingClientRect().top ?? Infinity) < 160,
      );
      setCurrent(passed.at(-1)?.id);
    };
    mark();
    window.addEventListener("scroll", mark, { passive: true });
    return () => window.removeEventListener("scroll", mark);
  }, [headings]);
  return (
    <nav className={styles.contents} aria-labelledby="contents-title">
      <h2 id="contents-title">In this article</h2>
      <ol>
        {headings.map(({ id, text }) => (
          <li key={id}>
            <a href={`#${id}`} aria-current={id === current ? "location" : undefined}>
              {text}
            </a>
          </li>
        ))}
      </ol>
    </nav>
  );
}
