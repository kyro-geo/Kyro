import Link from "next/link";
import { type ReactNode, Suspense } from "react";

import { CloseMenus } from "@/components/close-menus";
import { Icon } from "@/components/icon";
import { Logo } from "@/components/logo";
import { ThemeButton } from "@/components/theme-button";

import styles from "./public.module.css";

const RESOURCES = [
  { href: "/blog", label: "Blog" },
  { href: "/docs", label: "Documentation" },
  { href: "/#faq", label: "FAQs" },
];

const NAV = [
  { href: "/#features", label: "Features" },
  { href: "/pricing", label: "Pricing" },
];

/** The prototype's columns, as links to the page that explains each feature, plus the legal pages. */
const FOOTER = [
  {
    title: "Measure",
    links: [
      { href: "/docs/setup-and-crawl", label: "Website crawl" },
      { href: "/docs/cvi", label: "Visibility scoring" },
      { href: "/docs/ai-queries", label: "AI Queries" },
      { href: "/docs/competitors", label: "Competitors" },
    ],
  },
  {
    title: "Improve",
    links: [
      { href: "/docs/improve-pages", label: "Improve Pages" },
      { href: "/docs/blog-writer", label: "Blog Writer" },
      { href: "/docs/page-builder", label: "Page Builder" },
      { href: "/docs/off-site", label: "Off-Site" },
    ],
  },
  {
    title: "Kyro",
    links: [
      { href: "/about", label: "About us" },
      { href: "/pricing", label: "Pricing" },
      { href: "/docs/weekly-email", label: "Weekly email" },
      { href: "/blog", label: "Blog" },
      { href: "/docs", label: "Documentation" },
      { href: "/dashboard", label: "Open the app" },
    ],
  },
  {
    title: "Legal",
    links: [
      { href: "/terms", label: "Terms of Service" },
      { href: "/privacy", label: "Privacy Policy" },
      { href: "/refunds", label: "Refund Policy" },
      { href: "/cookies", label: "Cookie notice" },
    ],
  },
];

/** The public site's frame (S-1, FR-9.1): navigation, theme toggle and footer. */
export default function PublicLayout({ children }: { children: ReactNode }) {
  return (
    <div className={styles.site}>
      <a href="#content" className={styles.skip}>
        Skip to content
      </a>
      <header className={styles.header}>
        {/* It reads the address, which a static page has only in the browser. */}
        <Suspense>
          <CloseMenus />
        </Suspense>
        <nav className={styles.bar} aria-label="Main">
          <Link href="/" className={styles.brand}>
            <Logo size={30} />
            <span>Kyro</span>
          </Link>
          <ul className={styles.links}>
            {NAV.map((item) => (
              <li key={item.href}>
                <Link href={item.href}>{item.label}</Link>
              </li>
            ))}
            <li>
              <details data-menu>
                <summary>
                  Resources <small aria-hidden="true">▾</small>
                </summary>
                <ul>
                  {RESOURCES.map((item) => (
                    <li key={item.href}>
                      <Link href={item.href}>{item.label}</Link>
                    </li>
                  ))}
                </ul>
              </details>
            </li>
            <li>
              <Link href="/about">About us</Link>
            </li>
          </ul>
          <div className={styles.actions}>
            <Link href="/login" className={styles.signin}>
              Sign in
            </Link>
            <ThemeButton />
            <Link href="/signup" className={styles.start}>
              Get started
            </Link>
            <details className={styles.menu} data-menu>
              <summary>
                <Icon name="menu" size={22} />
                <span className="hidden-text">Menu</span>
              </summary>
              <ul>
                {[...NAV, ...RESOURCES, { href: "/about", label: "About us" }].map((item) => (
                  <li key={item.href}>
                    <Link href={item.href}>{item.label}</Link>
                  </li>
                ))}
                <li>
                  <Link href="/login">Sign in</Link>
                </li>
              </ul>
            </details>
          </div>
        </nav>
      </header>
      <main id="content" className={styles.main}>
        {children}
      </main>
      <footer className={styles.footer}>
        <div className={styles.columns}>
          <div>
            <p className={styles.word}>Kyro</p>
            <p>
              Measures how often AI assistants name your business, explains why, and helps you fix
              your pages. You publish; Kyro never does.
            </p>
          </div>
          {FOOTER.map((column) => (
            <div key={column.title}>
              <h2>{column.title}</h2>
              <ul>
                {column.links.map((item) => (
                  <li key={item.href}>
                    <Link href={item.href}>{item.label}</Link>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
        <p className={styles.fine}>
          © 2026 Kyro. A BSSE Final Year Project. Payments by Stripe (USD) and Safepay (PKR); both
          run in test mode, and no real payment is taken yet. Kyro is not affiliated with OpenAI,
          Google, Perplexity or Anthropic. Kyro cannot guarantee rankings, mentions in AI answers,
          traffic or customers.
        </p>
      </footer>
    </div>
  );
}
