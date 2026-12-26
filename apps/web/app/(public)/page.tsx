import type { Metadata } from "next";
import Link from "next/link";
import type { ReactNode } from "react";

import { publicCatalog } from "@/lib/api";
import { ARTICLES } from "@/lib/articles";
import { ENGINE_NAMES } from "@/lib/competitors";
import { currencyOf, periodOf, trialPlan } from "@/lib/pricing";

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
  const trial = catalog && trialPlan(catalog);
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
            Kyro asks {engines.length > 0 ? listed(engines) : "AI assistants"} what your customers
            ask. You see who gets named, why, and which page to fix first.
          </p>
          <Address />
          <p className={styles.small}>
            Free for as long as you like.
            {trial && ` ${trial.trial_days}-day ${trial.name} trial, no card needed.`} Pay in PKR or
            USD. The board shows sample answers.
          </p>
          <div className={styles.engines}>
            {engines.length > 0 && (
              <span>
                <b>Measured on</b> {engines.join(" · ")}
              </span>
            )}
            <span>
              <b>Connected to</b> Google Analytics · Search Console
            </span>
          </div>
        </div>
      </section>

      <section id="features" className={styles.section} aria-labelledby="features-title">
        <Head id="features-title" title="From a web address to a clear next step">
          Four steps, repeated every week. Your own numbers appear once your site is measured.
        </Head>
        <Demo />
      </section>

      <section className={styles.section} aria-labelledby="start-title">
        <Head id="start-title" title="The questions behind your score">
          Your board starts empty. Kyro asks each engine, reads the answer for your name and fills
          in the tile.
        </Head>
        <FirstQuestions />
      </section>

      <section id="pricing" className={styles.section} aria-labelledby="pricing-title">
        <Head id="pricing-title" title="Start free. Pay when it earns its place.">
          Billed monthly or yearly. Cancel any time.
        </Head>
        <PricingSection catalog={catalog} currency={currency} period={period} path="/" />
      </section>

      <section className={styles.section} aria-labelledby="learn-title">
        <Head id="learn-title" title="How AI search chooses its answers">
          Short, practical reading on AI visibility. <Link href="/blog">Read all guides</Link>
        </Head>
        <ArticleCards articles={ARTICLES.slice(0, 3)} lead />
      </section>

      <section id="faq" className={styles.section} aria-labelledby="faq-title">
        <div className={styles.faq}>
          <div>
            <h2 id="faq-title">Before you start</h2>
            <p>
              More in the <Link href="/docs">Documentation</Link>.
            </p>
          </div>
          {faqs(catalog).map(({ q, a }) => (
            <div key={q}>
              <h3>{q}</h3>
              <p>{a}</p>
            </div>
          ))}
        </div>
      </section>

      <section id="about" className={styles.about} aria-labelledby="about-title">
        <h2 id="about-title">Built to be believed</h2>
        <div>
          <p>
            Kyro measures what AI assistants say and shows how sure each number is. It never
            promises rankings, traffic or customers. It is a BSSE Final Year Project, made for small
            and medium businesses in Pakistan and abroad.
          </p>
          <Link href="/signup">Check my business</Link>
        </div>
      </section>
    </>
  );
}

const listed = (names: string[]) =>
  names.length > 1 ? `${names.slice(0, -1).join(", ")} and ${names.at(-1)}` : names[0];

function Head({ id, title, children }: { id: string; title: string; children: ReactNode }) {
  return (
    <div className={styles.head}>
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
