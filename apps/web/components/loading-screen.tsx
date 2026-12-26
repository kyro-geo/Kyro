"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { SCREENS } from "@/lib/screens";

import styles from "./shell.module.css";
import { Icon, type IconName } from "./icon";

/**
 * Shown at once after a click, while the server reads the page's data (D-124). It has the menu and
 * grey blocks, never a number: nothing here is data.
 */
export default function LoadingScreen() {
  const path = usePathname();
  const link = (href: string, sign: IconName, name: string) => (
    <Link key={href} href={href} aria-current={path === href ? "page" : undefined}>
      <Icon name={sign} />
      {name}
    </Link>
  );
  return (
    <div className={styles.shell}>
      <aside className={styles.sidebar}>
        <p className={styles.logo}>
          <span aria-hidden="true">K</span> Kyro
        </p>
        <nav aria-label="Main">
          {SCREENS.map((screen) => link(screen.href, screen.id, screen.name))}
          <p className={styles.group}>Public site</p>
          {link("/", "home", "Landing page")}
          {link("/settings", "settings", "Settings")}
          {link("/help", "help", "Help")}
        </nav>
      </aside>
      <div className={styles.body}>
        <div className={styles.top} />
        <main className={styles.content}>
          <p className="hidden-text" role="status">
            Loading…
          </p>
          <div className={styles.waiting} aria-hidden="true">
            <i />
            <i />
            <i />
            <i />
          </div>
        </main>
      </div>
    </div>
  );
}
