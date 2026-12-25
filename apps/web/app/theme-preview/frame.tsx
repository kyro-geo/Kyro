"use client";

import Link from "next/link";
import { type ReactNode, useLayoutEffect, useState } from "react";

import styles from "./frame.module.css";
import { THEMES } from "./themes";

const SCREENS = [
  { id: "home", name: "Landing" },
  { id: "dashboard", name: "Dashboard" },
] as const;

/** The switcher. Temporary: the route goes once a theme is chosen. */
export function Frame({
  theme,
  screen,
  mode,
  bare,
  children,
}: {
  theme: string;
  screen: string;
  mode: "light" | "dark";
  /** Without the switcher, for the two panes of the comparison. */
  bare: boolean;
  children: ReactNode;
}) {
  const [run, setRun] = useState(0);
  const to = (t: string, s: string, m?: string) =>
    `/theme-preview?theme=${t}&screen=${s}${m ? `&mode=${m}` : ""}`;
  // The page's own light/dark button still works after this. The choice is not stored.
  useLayoutEffect(() => {
    document.documentElement.dataset.theme = mode;
  }, [mode, theme]);
  if (bare) return children;
  return (
    <>
      <div key={`${theme}-${screen}-${run}`}>{children}</div>
      <nav className={styles.bar} aria-label="Theme preview">
        <div>
          {THEMES.map((t) => (
            <Link key={t.id} href={to(t.id, screen)} aria-current={t.id === theme || undefined}>
              {t.name}
              <small>{t.language}</small>
            </Link>
          ))}
        </div>
        <div>
          <Link href={`/theme-preview/compare?screen=${screen}`}>Compare Vitrine layouts</Link>
        </div>
        <div>
          {SCREENS.map((s) => (
            <Link
              key={s.id}
              href={to(theme, s.id, mode)}
              aria-current={s.id === screen || undefined}
            >
              {s.name}
            </Link>
          ))}
        </div>
        <div>
          {(["light", "dark"] as const).map((m) => (
            <Link key={m} href={to(theme, screen, m)} aria-current={m === mode || undefined}>
              {m === "light" ? "Light" : "Dark"}
            </Link>
          ))}
          <button type="button" onClick={() => setRun(run + 1)}>
            Replay motion
          </button>
        </div>
      </nav>
    </>
  );
}
