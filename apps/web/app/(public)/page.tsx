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
          Know if AI <EngineSigns />
          <span className={styles.hatch}>recommends you</span>
        </h1>
        <p>
          Kyro asks {engines.length > 0 ? listed(engines) : "AI assistants"} what your customers
          ask. You see who gets named, why, and which page to fix first.
        </p>
        <div className={styles.cta}>
          <Link href="/signup" className={styles.ink}>
            Check your business
          </Link>
          <a href="#features">How it works</a>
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
        <span className={styles.chip}>Sample data</span>
        <h2 id="features-title">From a web address to a clear next step</h2>
        <p>Four steps, repeated every week. Your own numbers appear once your site is measured.</p>
        <Demo />
      </section>

      <section id="pricing" className={styles.section} aria-labelledby="pricing-title">
        <p className={styles.eyebrow}>Pricing</p>
        <h2 id="pricing-title">Start free. Pay when it earns its place.</h2>
        <p className={styles.lead}>Billed monthly or yearly. Cancel any time.</p>
        <PricingSection catalog={catalog} currency={currency} period={period} path="/" />
      </section>

      <section className={styles.section} aria-labelledby="start-title">
        <h2 id="start-title">The questions behind your score</h2>
        <p className={styles.lead}>
          Choose a trade and a city to see the first questions Kyro asks. It reads every answer for
          your name.
        </p>
        <FirstQuestions>
          <Analyze id="start-url" />
          <TrialLine trial={trial} />
        </FirstQuestions>
      </section>

      <section className={styles.section} aria-labelledby="learn-title">
        <p className={styles.center}>
          <span className={styles.badge}>Guides</span>
        </p>
        <h2 id="learn-title">How AI search chooses its answers</h2>
        <p className={styles.lead}>
          Short, practical reading on generative engine optimization, structured data and AI
          visibility.
        </p>
        <ArticleCards articles={ARTICLES.slice(0, 3)} />
        <p className={styles.center}>
          <Link href="/blog" className={styles.plain}>
            Read all guides
          </Link>
        </p>
      </section>

      <section id="faq" className={styles.section} aria-labelledby="faq-title">
        <h2 id="faq-title">Before you start</h2>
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
          <h2 id="about-title">Built to be believed</h2>
          <p className={styles.lead}>
            Kyro measures what AI assistants say and shows how sure each number is. It never
            promises rankings, traffic or customers. It is a BSSE Final Year Project, made for small
            and medium businesses in Pakistan and abroad.
          </p>
        </div>
      </section>
    </>
  );
}

const listed = (names: string[]) =>
  names.length > 1 ? `${names.slice(0, -1).join(", ")} and ${names.at(-1)}` : names[0];

function TrialLine({ trial, currencies }: { trial?: Plan | null; currencies?: boolean }) {
  return (
    <p className={styles.small}>
      Free for as long as you like.
      {trial && ` ${trial.trial_days}-day ${trial.name} trial, no card needed.`}
      {currencies && " Pay in PKR or USD."}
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
