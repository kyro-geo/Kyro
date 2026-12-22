import Link from "next/link";
import type { ReactNode } from "react";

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

const LEGAL = [
  { href: "/terms", label: "Terms of Service" },
  { href: "/privacy", label: "Privacy Policy" },
  { href: "/refunds", label: "Refund Policy" },
  { href: "/cookies", label: "Cookie notice" },
];

/** The public site's frame (S-1, FR-9.1): navigation, theme toggle and footer. */
export default function PublicLayout({ children }: { children: ReactNode }) {
  return (
    <div className={styles.site}>
      <a href="#content" className={styles.skip}>
        Skip to content
      </a>
      <header className={styles.header}>
        <nav className={styles.bar} aria-label="Main">
          <Link href="/" className={styles.brand}>
            <Logo />
            <span>
              kyro<span>.</span>
            </span>
          </Link>
          <ul className={styles.links}>
            {NAV.map((item) => (
              <li key={item.href}>
                <Link href={item.href}>{item.label}</Link>
              </li>
            ))}
            <li>
              <details>
                <summary>Resources</summary>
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
              <Link href="/#about">About us</Link>
            </li>
            <li>
              <Link href="/login">Sign in</Link>
            </li>
          </ul>
          <details className={styles.menu}>
            <summary>Menu</summary>
            <ul>
              {[...NAV, ...RESOURCES, { href: "/#about", label: "About us" }].map((item) => (
                <li key={item.href}>
                  <Link href={item.href}>{item.label}</Link>
                </li>
              ))}
              <li>
                <Link href="/login">Sign in</Link>
              </li>
              <li>
                <Link href="/signup">Get started</Link>
              </li>
            </ul>
          </details>
          <div className={styles.actions}>
            <ThemeButton />
            <Link href="/signup" className={`button primary ${styles.wide}`}>
              Get started
            </Link>
          </div>
        </nav>
      </header>
      <main id="content" className={styles.main}>
        {children}
      </main>
      <footer className={styles.footer}>
        <div className={styles.columns}>
          <div>
            <h2>Kyro</h2>
            <p>
              Measures how often AI assistants name your business, explains why, and helps you fix
              your pages. You publish; Kyro never does.
            </p>
          </div>
          <div>
            <h2>Product</h2>
            <ul>
              <li>
                <Link href="/#features">Features</Link>
              </li>
              <li>
                <Link href="/pricing">Pricing</Link>
              </li>
              <li>
                <Link href="/signup">Create account</Link>
              </li>
              <li>
                <Link href="/login">Sign in</Link>
              </li>
            </ul>
          </div>
          <div>
            <h2>Resources</h2>
            <ul>
              {RESOURCES.map((item) => (
                <li key={item.href}>
                  <Link href={item.href}>{item.label}</Link>
                </li>
              ))}
            </ul>
          </div>
          <div>
            <h2>Legal</h2>
            <ul>
              {LEGAL.map((item) => (
                <li key={item.href}>
                  <Link href={item.href}>{item.label}</Link>
                </li>
              ))}
            </ul>
          </div>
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
