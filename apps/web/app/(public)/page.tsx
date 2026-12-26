import type { Metadata } from "next";
import Link from "next/link";
import type { ReactNode } from "react";

import { publicCatalog } from "@/lib/api";
import { ARTICLES } from "@/lib/articles";
import { ENGINE_NAMES } from "@/lib/competitors";
import { currencyOf, periodOf } from "@/lib/pricing";

import { ArticleCards } from "./blog/cards";
import { Board } from "./board";
import { Demo } from "./demo";
import { faqs } from "./faq";
import { FirstQuestions } from "./first-questions";
import styles from "./landing.module.css";
import { PricingSection } from "./pricing-section";

// FR-9.2: the regional discovery terms are in the title and description.
export const metadata: Metadata = {
  title: "Kyro · Get your business named in AI answers (ChatGPT, Gemini, Perplexity)",
  description:
    "See how often ChatGPT, Gemini and Perplexity name your business, for small businesses in " +
    "Pakistan and abroad: accountants, clinics, schools, agencies and shops in Lahore, Karachi " +
    "and Islamabad. Pay in PKR or USD.",
};

/** The landing page (S-1, FR-9.1 to FR-9.4). Every number on it comes from the configuration. */
export default async function Landing({ searchParams }: PageProps<"/">) {
  const params = await searchParams;
  const catalog = await publicCatalog();
  const currency = currencyOf(params.currency);
  const period = periodOf(params.period);
  const engines = catalog
    ? [...new Set(catalog.plans.flatMap((p) => p.engines))].map((e) => ENGINE_NAMES[e] ?? e)
    : [];
  return (
    <>
      <section className={styles.hero}>
        <Board />
        <div className={styles.say}>
          <h1>Know if AI recommends you</h1>
          <p className={styles.lead}>
            Your customers now ask {engines.length > 0 ? listed(engines) : "AI assistants"} who to
            choose. Kyro shows whether they name you, who they name instead, and which page to fix
            first.
          </p>
          <Address />
        </div>
      </section>

      <section id="features" className={styles.section} aria-labelledby="features-title">
        <Head id="features-title" title="Watch the four moves Kyro runs on a site">
          Kyro reads your site, measures how often AI names you, drafts the fix and checks whether
          it worked. Add your website to see your own numbers.
        </Head>
        <Demo />
      </section>

      <section className={styles.section} aria-labelledby="start-title">
        <Head id="start-title" title="The next buyer is asking an AI right now">
          Find out whether it names you, and fix it if it doesn’t.
        </Head>
        <FirstQuestions />
      </section>

      <section id="pricing" className={styles.section} aria-labelledby="pricing-title">
        <Head id="pricing-title" over="Pricing" title="Plans you can read in one minute">
          Month to month, or yearly. Cancel any time.
        </Head>
        <PricingSection catalog={catalog} currency={currency} period={period} path="/" />
      </section>

      <section className={styles.section} aria-labelledby="learn-title">
        <Head id="learn-title" over="Learn GEO" title="Learn how AI search picks its answers">
          Plain-language guides on generative engine optimization, structured data and measuring AI
          visibility.
        </Head>
        <ArticleCards articles={ARTICLES.slice(0, 3)} lead />
        <p className={styles.all}>
          <Link href="/blog" className="button">
            View all articles →
          </Link>
        </p>
      </section>

      <section id="faq" className={styles.section} aria-labelledby="faq-title">
        <div className={styles.faq}>
          <div>
            <h2 id="faq-title">Questions people ask first</h2>
          </div>
          {faqs(catalog).map(({ q, a }) => (
            <div key={q}>
              <h3>{q}</h3>
              <p>{a}</p>
            </div>
          ))}
        </div>
      </section>
    </>
  );
}

const listed = (names: string[]) =>
  names.length > 1 ? `${names.slice(0, -1).join(", ")} and ${names.at(-1)}` : names[0];

function Head({
  id,
  over,
  title,
  children,
}: {
  id: string;
  /** A short line above the heading. */
  over?: string;
  title: string;
  children: ReactNode;
}) {
  return (
    <div className={styles.head}>
      {over && <p className={styles.over}>{over}</p>}
      <h2 id={id}>{title}</h2>
      <p>{children}</p>
    </div>
  );
}

/** The address box (FR-9.3): the address goes to sign-up and on to setup, pre-filled. */
function Address() {
  return (
    <form action="/signup" method="get" className={styles.address}>
      <label htmlFor="hero-url">Your website</label>
      <div>
        <input
          id="hero-url"
          name="site"
          placeholder="yourbusiness.com"
          autoComplete="url"
          autoCapitalize="none"
          spellCheck={false}
          maxLength={253}
          required
        />
        <button type="submit" className="primary">
          Check my business
        </button>
      </div>
    </form>
  );
}
