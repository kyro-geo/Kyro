import type { ReactNode } from "react";

import { logOut } from "@/app/(auth)/actions";
import { api, type AccountRights, type Brand, type BrandOverview } from "@/lib/api";
import { place } from "@/lib/words";

import styles from "./shell.module.css";
import { BrandSwitcher } from "./brand-switcher";
import { ThemeButton } from "./theme-button";

/** The order of the prototype. A name without a screen below is shown as coming soon. */
const NAV = [
  "Dashboard",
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

const SCREENS = [
  { id: "dashboard", name: "Dashboard", href: "/dashboard" },
  { id: "scan", name: "Website Scan", href: "/scan" },
  { id: "queries", name: "AI Queries", href: "/queries" },
  { id: "competitors", name: "Competitors", href: "/competitors" },
  { id: "improve", name: "Improve Pages", href: "/improve" },
  { id: "results", name: "Results", href: "/results" },
  { id: "blog", name: "Blog Writer", href: "/blog-writer" },
  { id: "pages", name: "Page Builder", href: "/page-builder" },
  { id: "offsite", name: "Off-Site", href: "/offsite" },
  { id: "settings", name: "Settings", href: "/settings" },
] as const;

type Screen = (typeof SCREENS)[number]["id"];

/**
 * The frame of the app. Screens that do not exist yet are named, but cannot be opened (D-019). The
 * plan tag comes from the server's entitlements, never from the page.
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
  const [rights, overview] = await Promise.all([
    api<AccountRights>("GET", "/account/entitlements"),
    api<BrandOverview>("GET", "/account/brands"),
  ]);
  const line = overview.ok ? overview.data.brands.find((b) => b.id === brand?.id) : undefined;
  const links = (className?: string) =>
    SCREENS.map((screen) => (
      <a
        key={screen.id}
        href={screen.href}
        className={className}
        aria-current={screen.id === current ? "page" : undefined}
      >
        {screen.name}
      </a>
    ));
  return (
    <div className={styles.shell}>
      <aside className={styles.sidebar}>
        <p className={styles.logo}>
          <span aria-hidden="true">K</span> Kyro
        </p>
        <nav aria-label="Main">
          {NAV.map((name) => {
            const link = links().find((a) => SCREENS.find((x) => x.name === name)?.id === a.key);
            return (
              link ?? (
                <span key={name}>
                  {name} <small>Coming soon</small>
                </span>
              )
            );
          })}
        </nav>
      </aside>
      <div className={styles.body}>
        <header className={styles.top}>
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
          <nav aria-label="Main, small screens" className={styles.phoneNav}>
            {links()}
          </nav>
          <div className="row push">
            {rights.ok && <span className="tag">{rights.data.plan.name} plan</span>}
            <ThemeButton />
            <form action={logOut}>
              <button type="submit">Sign out</button>
            </form>
          </div>
        </header>
        <main className={styles.content}>
          {line && line.status === "active" && !line.measured && current !== "settings" && (
            <p className="note info" role="status">
              First measurement in progress for {brand?.name ?? brand?.domain}. Numbers appear here
              when its first answers arrive.
            </p>
          )}
          {children}
        </main>
      </div>
    </div>
  );
}
