import type { ReactNode } from "react";

import { logOut } from "@/app/(auth)/actions";
import type { Brand } from "@/lib/api";
import { place } from "@/lib/words";

import styles from "./shell.module.css";
import { ThemeButton } from "./theme-button";

const LATER = [
  "Website Scan",
  "AI Queries",
  "Competitors",
  "Improve Pages",
  "Results",
  "Blog Writer",
  "Page Builder",
  "Off-Site",
  "Settings",
];

/** The frame of the app. Screens that do not exist yet are named, but cannot be opened (D-019). */
export function Shell({ brand, children }: { brand: Brand; children: ReactNode }) {
  return (
    <div className={styles.shell}>
      <aside className={styles.sidebar}>
        <p className={styles.logo}>
          <span aria-hidden="true">K</span> Kyro
        </p>
        <nav aria-label="Main">
          <a href="/dashboard" aria-current="page">
            Dashboard
          </a>
          {LATER.map((name) => (
            <span key={name}>
              {name} <small>Coming soon</small>
            </span>
          ))}
        </nav>
      </aside>
      <div className={styles.body}>
        <header className={styles.top}>
          <div className={styles.brand}>
            <strong>{brand.name ?? brand.domain}</strong>
            <small>{place(brand.city, brand.country) || brand.domain}</small>
          </div>
          <div className="row push">
            <span className="tag">Free plan</span>
            <ThemeButton />
            <form action={logOut}>
              <button type="submit">Sign out</button>
            </form>
          </div>
        </header>
        <main className={styles.content}>{children}</main>
      </div>
    </div>
  );
}
