import Link from "next/link";
import type { ReactNode } from "react";

import { logOut } from "@/app/(auth)/actions";
import {
  type AccountProfile,
  type AccountRights,
  type AssistantState,
  api,
  type Brand,
  type BrandOverview,
  type Catalog,
} from "@/lib/api";
import { lockFor } from "@/lib/locks";
import { place } from "@/lib/words";

import styles from "./shell.module.css";
import { Assistant } from "./assistant";
import { BrandSwitcher } from "./brand-switcher";
import { ThemeButton } from "./theme-button";

/** The prototype's order and signs. `feature` is what locks the screen on a smaller plan. */
const SCREENS = [
  { id: "dashboard", sign: "▦", name: "Dashboard", href: "/dashboard" },
  { id: "scan", sign: "◎", name: "Website Scan", href: "/scan" },
  { id: "queries", sign: "🔍", name: "AI Queries", href: "/queries" },
  {
    id: "competitors",
    sign: "⇄",
    name: "Competitors",
    href: "/competitors",
    feature: "share_of_voice",
  },
  { id: "improve", sign: "✦", name: "Improve Pages", href: "/improve" },
  { id: "results", sign: "✔", name: "Results", href: "/results", feature: "results" },
  { id: "blog", sign: "✎", name: "Blog Writer", href: "/blog-writer" },
  { id: "pages", sign: "▤", name: "Page Builder", href: "/page-builder", feature: "page_builder" },
  { id: "offsite", sign: "🔗", name: "Off-Site", href: "/offsite" },
] as const;

type Screen = (typeof SCREENS)[number]["id"] | "settings" | "help";

/** The first letters of the customer's name, or of the email address when no name is set. */
export function initials(name: string | null | undefined, email: string): string {
  const words = (name ?? "").trim().split(/\s+/).filter(Boolean);
  const letters = words.length > 1 ? [words[0], words.at(-1)] : [words[0] ?? email];
  return letters
    .map((word) => [...(word ?? "")][0] ?? "")
    .join("")
    .toUpperCase();
}

/**
 * The frame of the app. The plan tag and the locks come from the server's entitlements, never from
 * the page. A locked screen can still be opened: it says which plan has it.
 */
export async function Shell({
  brand,
  current,
  children,
}: {
  brand?: Brand;
  current: Screen;
  children: ReactNode;
}) {
  const [rights, overview, catalog, profile, assistant] = await Promise.all([
    api<AccountRights>("GET", "/account/entitlements"),
    api<BrandOverview>("GET", "/account/brands"),
    api<Catalog>("GET", "/plans"),
    api<AccountProfile>("GET", "/account/profile"),
    brand ? api<AssistantState>("GET", "/assistant") : null,
  ]);
  const line = overview.ok ? overview.data.brands.find((b) => b.id === brand?.id) : undefined;
  const lockOf = (feature: string) =>
    rights.ok && catalog.ok ? lockFor(catalog.data.plans, rights.data.features, feature) : null;
  const screens = SCREENS.map((screen) => {
    const lock = "feature" in screen ? lockOf(screen.feature) : null;
    return (
      <a
        key={screen.id}
        href={screen.href}
        aria-current={screen.id === current ? "page" : undefined}
      >
        <span aria-hidden="true">{screen.sign}</span>
        {screen.name}
        {lock && (
          <span className={styles.lock} title={lock.name ? `${lock.name} plan` : undefined}>
            <span aria-hidden="true">🔒</span>
            <span className="hidden-text">Needs {lock.name ?? "a bigger plan"}</span>
          </span>
        )}
      </a>
    );
  });
  const others = (
    <>
      <Link href="/">
        <span aria-hidden="true">⌂</span>Landing page
      </Link>
      <a href="/settings" aria-current={current === "settings" ? "page" : undefined}>
        <span aria-hidden="true">⚙</span>Settings
      </a>
      <a href="/help" aria-current={current === "help" ? "page" : undefined}>
        <span aria-hidden="true">?</span>Help
      </a>
    </>
  );
  return (
    <div className={styles.shell}>
      <aside className={styles.sidebar}>
        <p className={styles.logo}>
          <span aria-hidden="true">K</span> Kyro
        </p>
        <nav aria-label="Main">
          {screens}
          <p className={styles.group}>Public site</p>
          {others}
        </nav>
      </aside>
      <div className={styles.body}>
        <header className={styles.top}>
          <details className={styles.phoneNav}>
            <summary aria-label="Menu">☰</summary>
            <nav aria-label="Main, small screens">
              {screens}
              {others}
            </nav>
          </details>
          {brand && overview.ok ? (
            <BrandSwitcher
              brand={brand}
              overview={overview.data}
              planName={rights.ok ? rights.data.plan.name : ""}
            />
          ) : (
            <div className={styles.brand}>
              <strong>{brand ? (brand.name ?? brand.domain) : "Kyro"}</strong>
              {brand && <small>{place(brand.city, brand.country) || brand.domain}</small>}
            </div>
          )}
          <div className={styles.tools}>
            {rights.ok && (
              <a className={`tag ${styles.plan}`} href="/settings?tab=billing">
                {rights.data.plan.name} plan
              </a>
            )}
            <ThemeButton />
            <details className={styles.account}>
              <summary aria-label="Your account">
                {profile.ok ? initials(profile.data.display_name, profile.data.email) : "☺"}
              </summary>
              <div className={styles.menu}>
                <a href="/settings">Settings</a>
                <a href="/help">Help</a>
                <form action={logOut}>
                  <button type="submit">Sign out</button>
                </form>
              </div>
            </details>
          </div>
        </header>
        <main className={styles.content}>
          {line &&
            line.status === "active" &&
            !line.measured &&
            current !== "settings" &&
            current !== "help" && (
              <p className="note info" role="status">
                First measurement in progress for {brand?.name ?? brand?.domain}. Numbers appear
                here when its first answers arrive.
              </p>
            )}
          {children}
        </main>
      </div>
      {brand && assistant?.ok && assistant.data.enabled && (
        <Assistant brand={brand.id} screen={current} left={assistant.data.left} />
      )}
    </div>
  );
}
