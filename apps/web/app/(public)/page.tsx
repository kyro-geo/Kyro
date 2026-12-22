import type { Metadata } from "next";
import Link from "next/link";
import type { ReactNode } from "react";

import { publicCatalog } from "@/lib/api";
import { ARTICLES } from "@/lib/articles";
import { ENGINE_NAMES } from "@/lib/competitors";
import { currencyOf, periodOf, trialPlan } from "@/lib/pricing";

import { ArticleCards } from "./blog/cards";
import { faqs } from "./faq";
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
          Get your business named in <em>AI answers</em>
        </h1>
        <p className={styles.lead}>
          When buyers ask an AI assistant for a recommendation, are you named? Kyro measures it,
          explains why, and drafts the fixes for your pages. You publish them; Kyro never does.
        </p>
        <div className={styles.cta}>
          <Link href="/signup" className="button primary">
            Start free
          </Link>
          <a href="#features" className="button">
            See how it works
          </a>
        </div>
        {trial && (
          <p className={styles.center}>
            Free plan. {trial.trial_days}-day {trial.name} trial, no card needed. Pay in USD or PKR.
          </p>
        )}
        {engines.length > 0 && (
          <p className={styles.engines}>
            Measured on {engines.join(" · ")}, through their official APIs.
          </p>
        )}
        <Analyze id="hero-url" />
      </section>

      <section id="features" className={styles.section} aria-labelledby="features-title">
        <p className={styles.eyebrow}>How it works</p>
        <h2 id="features-title">Four steps, every week</h2>
        <p className={styles.lead}>
          The examples below are samples that show the shape of each result. Your own numbers appear
          only after Kyro has measured your site.
        </p>
        <Steps />
      </section>

      <section id="pricing" className={styles.section} aria-labelledby="pricing-title">
        <p className={styles.eyebrow}>Pricing</p>
        <h2 id="pricing-title">Plans you can read in one minute</h2>
        <p className={styles.lead}>Month to month, or yearly. Cancel any time.</p>
        <PricingSection catalog={catalog} currency={currency} period={period} path="/" />
      </section>

      <section className={styles.section} aria-labelledby="start-title">
        <h2 id="start-title">The next buyer is asking an AI right now</h2>
        <p className={styles.lead}>Find out whether it names you, and fix it if it does not.</p>
        <Analyze id="start-url" />
      </section>

      <section className={styles.section} aria-labelledby="learn-title">
        <p className={styles.eyebrow}>Learn GEO</p>
        <h2 id="learn-title">Learn how AI search picks its answers</h2>
        <p className={styles.lead}>
          Plain-language guides on generative engine optimization, structured data and measuring AI
          visibility.
        </p>
        <ArticleCards articles={ARTICLES.slice(0, 3)} />
        <p className={styles.center}>
          <Link href="/blog">View all articles →</Link>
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

/** "Analyze my website" (FR-9.3): the address goes to sign-up and on to setup, pre-filled. */
function Analyze({ id }: { id: string }) {
  return (
    <form action="/signup" method="get" className={styles.analyze}>
      <label htmlFor={id}>Your website</label>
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
      <button type="submit" className="primary">
        Analyze my website
      </button>
    </form>
  );
}

function Steps() {
  return (
    <ol className={styles.steps}>
      <li className={styles.step}>
        <span className={styles.number}>Step 1</span>
        <h3>Crawl your site</h3>
        <p>Kyro reads your public pages and works out what you do, where and for whom.</p>
        <Sample>
          <p>Title · Meta description · Headings · Structured data</p>
          <p>Each check: passed, or what to fix</p>
        </Sample>
        <ul>
          <li>Follows robots.txt and your sitemap</li>
          <li>Readiness checks use no AI calls</li>
        </ul>
      </li>
      <li className={styles.step}>
        <span className={styles.number}>Step 2</span>
        <h3>Score your visibility</h3>
        <p>Kyro asks the engines the questions your buyers ask, and reads the answers for you.</p>
        <Sample>
          <p>Named in k of n answers, per engine</p>
          <p>Score with its 95% confidence band</p>
          <p>Who was named instead</p>
        </Sample>
        <ul>
          <li>Bands, not one lucky answer</li>
          <li>Every answer is stored so you can read it</li>
        </ul>
      </li>
      <li className={styles.step}>
        <span className={styles.number}>Step 3</span>
        <h3>Rewrite what is weak</h3>
        <p>Drafts use only facts from your site or from you.</p>
        <Sample>
          <p>Before: We offer flexible pricing and great support.</p>
          <p>After: Plans start at [ADD VERIFIED PRICE] a month and include email support.</p>
        </Sample>
        <ul>
          <li>The fact guard blocks invented numbers</li>
          <li>Copy, download or open a GitHub pull request</li>
        </ul>
      </li>
      <li className={styles.step}>
        <span className={styles.number}>Step 4</span>
        <h3>Track what changed</h3>
        <p>Kyro measures again every week and compares changed pages with unchanged ones.</p>
        <Sample>
          <p>Open · In progress · Done · Verified</p>
          <p>“No visible change yet” when nothing moved</p>
        </Sample>
        <ul>
          <li>Observed after you published, never “caused”</li>
          <li>No promised traffic gains</li>
        </ul>
      </li>
    </ol>
  );
}

function Sample({ children }: { children: ReactNode }) {
  return (
    <div className={styles.sample}>
      <span className={styles.label}>Sample: no real data</span>
      {children}
    </div>
  );
}
