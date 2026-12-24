import Link from "next/link";
import type { ReactNode } from "react";

import { Logo } from "@/components/logo";
import { ThemeButton } from "@/components/theme-button";

import styles from "./auth.module.css";

export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <main className={styles.page}>
      <div className={styles.card}>
        <div className={styles.head}>
          <Link href="/" className={styles.logo}>
            <Logo />
            <span>
              kyro<span>.</span>
            </span>
          </Link>
          <ThemeButton />
        </div>
        {children}
      </div>
    </main>
  );
}
