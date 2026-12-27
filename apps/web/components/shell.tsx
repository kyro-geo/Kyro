import Link from "next/link";
import type { ReactNode } from "react";

import { logOut } from "@/app/(auth)/actions";
import {
  type AccountProfile,
  type AccountRights,
  type Admin,
  type AssistantState,
  api,
  type Brand,
  type BrandOverview,
  type Catalog,
  preload,
} from "@/lib/api";
import { lockFor } from "@/lib/locks";
import { CloseMenus } from "./close-menus";
import { ShowTarget } from "./show-target";
import { SCREENS } from "@/lib/screens";
import { place } from "@/lib/words";

import styles from "./shell.module.css";
import { Assistant } from "./assistant";
import { BrandSwitcher } from "./brand-switcher";
import { Icon } from "./icon";
import { Logo } from "./logo";
import { ThemeButton } from "./theme-button";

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

/** Called first by each page, so that the frame's data is read beside the page's own (D-124). */
export const preloadShell = () =>
  preload(
    "/account/entitlements",
    "/account/brands",
    "/plans",
    "/account/profile",
    "/assistant",
    "/admin/me",
  );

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
  const [rights, overview, catalog, profile, assistant, admin] = await Promise.all([
    api<AccountRights>("GET", "/account/entitlements"),
    api<BrandOverview>("GET", "/account/brands"),
    api<Catalog>("GET", "/plans"),
    api<AccountProfile>("GET", "/account/profile"),
    brand ? api<AssistantState>("GET", "/assistant") : null,
    api<Admin>("GET", "/admin/me"), // 404 for everyone who is not on the team (D-038).
  ]);
  const line = overview.ok ? overview.data.brands.find((b) => b.id === brand?.id) : undefined;
  const lockOf = (feature: string) =>
    rights.ok && catalog.ok ? lockFor(catalog.data.plans, rights.data.features, feature) : null;
  const screens = SCREENS.map((screen) => {
    const lock = "feature" in screen ? lockOf(screen.feature) : null;
    return (
      <Link
        key={screen.id}
        href={screen.href}
        title={screen.name}
        aria-current={screen.id === current ? "page" : undefined}
      >
        <Icon name={screen.id} />
        <span>{screen.name}</span>
        {lock && (
          <span className={styles.lock} title={lock.name ? `${lock.name} plan` : undefined}>
            <Icon name="lock" size={15} />
            <span className="hidden-text">Needs {lock.name ?? "a bigger plan"}</span>
          </span>
        )}
      </Link>
    );
  });
  const others = (
    <>
      <Link href="/" title="Landing page">
        <Icon name="home" />
        <span>Landing page</span>
      </Link>
      <Link
        href="/settings"
        title="Settings"
        aria-current={current === "settings" ? "page" : undefined}
      >
        <Icon name="settings" />
        <span>Settings</span>
      </Link>
      {admin.ok && (
        <Link href="/admin" title="Admin panel">
          <Icon name="admin" />
          <span>Admin panel</span>
        </Link>
      )}
    </>
  );
  return (
    <div className={styles.shell}>
      <aside className={styles.sidebar}>
        <div className={styles.logo}>
          <Logo size={30} />
          <span>Kyro</span>
        </div>
        <nav aria-label="Main">
          {screens}
          <p className={styles.group}>Public site</p>
          {others}
        </nav>
      </aside>
      <div className={styles.body}>
        <header className={styles.top}>
          <CloseMenus />
          <ShowTarget />
          <details className={styles.phoneNav} data-menu>
            <summary aria-label="Menu">
              <Icon name="menu" />
            </summary>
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
              <Link className={`tag ${styles.plan}`} href="/settings?tab=billing">
                {rights.data.plan.name} plan
              </Link>
            )}
            <ThemeButton />
            <details className={styles.account} data-menu>
              <summary aria-label="Your account">
                {profile.ok ? (
                  initials(profile.data.display_name, profile.data.email)
                ) : (
                  <Icon name="person" size={18} />
                )}
              </summary>
              <div className={styles.menu}>
                <Link href="/settings">Settings</Link>
                <Link href="/help">Help</Link>
                <form action={logOut}>
                  <button type="submit">Sign out</button>
                </form>
              </div>
            </details>
          </div>
        </header>
        <main className={styles.content}>
          {brand?.results_hidden && current !== "settings" && current !== "help" && (
            <p className="note info" role="status">
              Your last AI answers are older than the history your plan shows, so they are not
              shown. <Link href="/settings?tab=billing">See plans</Link>
            </p>
          )}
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
          {children ?? (
            // A page passes nothing when the API did not answer.
            <section className="card">
              <h1>Kyro could not load this page</h1>
              <p>Your data is safe. The server did not answer, so try again in a moment.</p>
              <a className="button" href={SCREENS.find((s) => s.id === current)?.href}>
                Try again
              </a>
            </section>
          )}
        </main>
      </div>
      {brand && assistant?.ok && assistant.data.enabled && (
        <Assistant brand={brand.id} screen={current} left={assistant.data.left} />
      )}
    </div>
  );
}
