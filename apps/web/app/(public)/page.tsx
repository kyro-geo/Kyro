import type { Metadata } from "next";
import Link from "next/link";

import { publicCatalog } from "@/lib/api";
import { ARTICLES } from "@/lib/articles";
import { ENGINE_NAMES } from "@/lib/competitors";
import { currencyOf, periodOf, type Plan, trialPlan } from "@/lib/pricing";

import { ArticleCards } from "./blog/cards";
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
        <h1>
          Get your brand into <EngineSigns />
          <span className={styles.hatch}>AI answers</span>
        </h1>
        <p>
          When buyers ask {engines.length > 0 ? listed(engines) : "an AI assistant"} for a
          recommendation, are you named? Kyro measures it, explains why, and drafts better pages for
          you to publish.
        </p>
        <div className={styles.cta}>
          <Link href="/signup" className={styles.ink}>
            Start free
          </Link>
          <a href="#features">See how it works</a>
        </div>
        <TrialLine trial={trial} currencies />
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
      </section>

      <section id="features" className={styles.dark} aria-labelledby="features-title">
        <span className={styles.chip}>Walk-through · sample data</span>
        <h2 id="features-title">Watch the four moves Kyro runs on a site</h2>
        <p>Crawl, score, rewrite, track. Your own numbers appear once your site is measured.</p>
        <Demo />
      </section>

      <section id="pricing" className={styles.section} aria-labelledby="pricing-title">
        <p className={styles.eyebrow}>Pricing</p>
        <h2 id="pricing-title">Plans you can read in one minute</h2>
        <p className={styles.lead}>Month to month, or yearly. Cancel any time.</p>
        <PricingSection catalog={catalog} currency={currency} period={period} path="/" />
      </section>

      <section className={styles.section} aria-labelledby="start-title">
        <h2 id="start-title">What do your customers ask AI?</h2>
        <p className={styles.lead}>
          Pick a trade and a city. These are the first questions Kyro asks, and it checks every
          answer for your name.
        </p>
        <FirstQuestions>
          <Analyze id="start-url" />
          <TrialLine trial={trial} />
        </FirstQuestions>
      </section>

      <section className={styles.section} aria-labelledby="learn-title">
        <p className={styles.center}>
          <span className={styles.badge}>Learn GEO</span>
        </p>
        <h2 id="learn-title">Learn how AI search picks its answers</h2>
        <p className={styles.lead}>
          Plain-language guides on generative engine optimization, structured data and measuring AI
          visibility.
        </p>
        <ArticleCards articles={ARTICLES.slice(0, 3)} />
        <p className={styles.center}>
          <Link href="/blog" className={styles.plain}>
            View all articles →
          </Link>
        </p>
      </section>

      <section id="faq" className={styles.section} aria-labelledby="faq-title">
        <h2 id="faq-title">Questions people ask first</h2>
        <div className={styles.faq}>
          {faqs(catalog).map(({ q, a }) => (
            <details key={q}>
              <summary>{q}</summary>
              <p>{a}</p>
            </details>
          ))}
        </div>
        <p className={styles.center}>
          More in the <Link href="/docs">Documentation</Link>.
        </p>
      </section>

      <section id="about" className={styles.section} aria-labelledby="about-title">
        <div className={styles.about}>
          <h2 id="about-title">About us</h2>
          <p className={styles.lead}>
            Kyro is built as a BSSE Final Year Project for small and medium businesses in Pakistan
            and abroad. It measures what AI assistants say, shows how sure each number is, and never
            promises rankings, traffic or customers.
          </p>
        </div>
      </section>
    </>
  );
}

const listed = (names: string[]) =>
  names.length > 1 ? `${names.slice(0, -1).join(", ")} or ${names.at(-1)}` : names[0];

function TrialLine({ trial, currencies }: { trial?: Plan | null; currencies?: boolean }) {
  return (
    <p className={styles.small}>
      Free plan for as long as you like.
      {trial && ` ${trial.trial_days}-day ${trial.name} trial, no card needed.`}
      {currencies && " Pay in USD or PKR."}
    </p>
  );
}

/** Plain signs for "engines and search data". The names are in the text below them. */
function EngineSigns() {
  return (
    <span className={styles.signs} aria-hidden="true">
      <i>
        <svg viewBox="0 0 24 24">
          <circle cx="12" cy="12" r="8.5" fill="none" stroke="#121214" strokeWidth="2.4" />
          <circle cx="12" cy="12" r="2.6" fill="#121214" />
        </svg>
      </i>
      <i>
        <svg viewBox="0 0 24 24">
          <path
            d="M12 2 C13 8 16 11 22 12 C16 13 13 16 12 22 C11 16 8 13 2 12 C8 11 11 8 12 2Z"
            fill="#4C7BF4"
          />
        </svg>
      </i>
      <i>
        <svg viewBox="0 0 24 24" stroke="#0E8F8A" strokeWidth="2.2" strokeLinecap="round">
          <path d="M12 3v18M4.2 7.5l15.6 9M19.8 7.5l-15.6 9" />
        </svg>
      </i>
      <i>
        <svg viewBox="0 0 24 24" fill="none" stroke="#D9573F" strokeWidth="2.4">
          <circle cx="10" cy="10" r="6.2" />
          <path d="M14.8 14.8 21 21" strokeLinecap="round" />
        </svg>
      </i>
      <i>
        <svg viewBox="0 0 24 24" fill="#E8A21B">
          <rect x="3" y="12" width="4.6" height="9" rx="1.2" />
          <rect x="9.7" y="7" width="4.6" height="14" rx="1.2" />
          <rect x="16.4" y="3" width="4.6" height="18" rx="1.2" />
        </svg>
      </i>
    </span>
  );
}

/** "Analyze my website" (FR-9.3): the address goes to sign-up and on to setup, pre-filled. */
function Analyze({ id }: { id: string }) {
  return (
    <form action="/signup" method="get" className={styles.analyze}>
      <label htmlFor={id} className="hidden-text">
        Your website
      </label>
      <input
        id={id}
        name="site"
        placeholder="yourbusiness.com"
        autoComplete="url"
        autoCapitalize="none"
        spellCheck={false}
        maxLength={253}
        required
      />
      <button type="submit">Analyze my website</button>
    </form>
  );
}
