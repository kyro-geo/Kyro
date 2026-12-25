import Link from "next/link";
import type { ReactNode } from "react";

import { ArticleCards } from "@/app/(public)/blog/cards";
import { Demo } from "@/app/(public)/demo";
import { faqs } from "@/app/(public)/faq";
import { FirstQuestions } from "@/app/(public)/first-questions";
import { PricingSection } from "@/app/(public)/pricing-section";
import { publicCatalog } from "@/lib/api";
import { ARTICLES } from "@/lib/articles";
import { trialPlan } from "@/lib/pricing";

import { Globe, Switch, Tilt } from "./scenes";
import { Steps } from "./steps";

/* Three other arrangements of the landing page. They use the page's own parts: the questions, the
   walk-through, the prices, the guides and the answers. No fact is added and none is left out. */

type Catalog = Awaited<ReturnType<typeof publicCatalog>>;

const LEAD =
  "Kyro asks ChatGPT, Gemini, Perplexity and Claude what your customers ask. You see who gets named, why, and which page to fix first.";

function Address({ id }: { id: string }) {
  return (
    <form action="/signup" method="get" className="tp-address">
      <label htmlFor={id}>Your website</label>
      <div>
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
        <button type="submit">Check my business</button>
      </div>
    </form>
  );
}

function Trial({ catalog }: { catalog: Catalog }) {
  const trial = catalog && trialPlan(catalog);
  return (
    <p className="tp-small">
      Free for as long as you like.
      {trial && ` ${trial.trial_days}-day ${trial.name} trial, no card needed.`}
    </p>
  );
}

function Head({ id, title, children }: { id: string; title: string; children?: ReactNode }) {
  return (
    <div className="tp-head">
      <h2 id={id}>{title}</h2>
      {children && <p>{children}</p>}
    </div>
  );
}

function Pricing({ catalog }: { catalog: Catalog }) {
  return (
    <section id="pricing" className="tp-section tp-pricing" aria-labelledby="pricing-title">
      <Head id="pricing-title" title="Start free. Pay when it earns its place.">
        Billed monthly or yearly. Cancel any time.
      </Head>
      <div>
        <PricingSection catalog={catalog} currency="PKR" period="month" path="/" />
      </div>
    </section>
  );
}

function Guides() {
  return (
    <section className="tp-section tp-guides" aria-labelledby="learn-title">
      <Head id="learn-title" title="How AI search chooses its answers">
        <Link href="/blog">Read all guides</Link>
      </Head>
      <ArticleCards articles={ARTICLES.slice(0, 3)} />
    </section>
  );
}

function Faq({ catalog }: { catalog: Catalog }) {
  return (
    <section id="faq" className="tp-section tp-faq" aria-labelledby="faq-title">
      <Head id="faq-title" title="Before you start">
        More in the <Link href="/docs">Documentation</Link>.
      </Head>
      <div>
        {faqs(catalog).map(({ q, a }) => (
          <details key={q}>
            <summary>{q}</summary>
            <p>{a}</p>
          </details>
        ))}
      </div>
    </section>
  );
}

function About() {
  return (
    <section id="about" className="tp-section tp-about" aria-labelledby="about-title">
      <h2 id="about-title">Built to be believed</h2>
      <p>
        Kyro measures what AI assistants say and shows how sure each number is. It never promises
        rankings, traffic or customers. It is a BSSE Final Year Project, made for small and medium
        businesses in Pakistan and abroad.
      </p>
    </section>
  );
}

/** Atlas: one tall opening screen with the globe, then a ledger that reads down the page. */
export async function Atlas() {
  const catalog = await publicCatalog();
  return (
    <>
      <section className="at-hero">
        <Globe />
        <h1>
          Know if AI <span>recommends you</span>
        </h1>
        <div>
          <p>{LEAD}</p>
          <Address id="hero-url" />
          <Trial catalog={catalog} />
        </div>
      </section>
      <section className="tp-section at-ledger" aria-labelledby="start-title">
        <Head id="start-title" title="The questions behind your score">
          Choose a trade and a city. Kyro reads every answer for your name.
        </Head>
        <FirstQuestions>{null}</FirstQuestions>
      </section>
      <section id="features" className="tp-section at-steps" aria-labelledby="features-title">
        <Head id="features-title" title="From a web address to a clear next step">
          Four steps, repeated every week.
        </Head>
        <Steps className="at-list" />
      </section>
      <Pricing catalog={catalog} />
      <Guides />
      <Faq catalog={catalog} />
      <About />
    </>
  );
}

/** Vitrine: words on the left, a stage of glass on the right, then a mosaic of panes. */
export async function Vitrine() {
  const catalog = await publicCatalog();
  return (
    <>
      <section className="vi-hero">
        <div className="vi-words">
          <h1>Know if AI recommends you</h1>
          <p>{LEAD}</p>
          <Address id="hero-url" />
          <Trial catalog={catalog} />
        </div>
        <Tilt className="vi-stage">
          <div className="vi-pane vi-answer">
            <small>Sample answer</small>
            <b>Which dentists in Lahore have good reviews?</b>
            <i />
            <i />
            <p>
              <mark>Your business</mark>
              <span>named second</span>
            </p>
            <i />
          </div>
          <div className="vi-pane vi-range">
            <small>Sample score</small>
            <strong>52</strong>
            <span className="vi-band" />
            <p>Likely between 38 and 66</p>
          </div>
          <div className="vi-pane vi-named">
            <small>Named instead</small>
            <p>Business A</p>
            <p>Business B</p>
            <p>Business C</p>
          </div>
        </Tilt>
      </section>
      <section id="features" className="tp-section" aria-labelledby="features-title">
        <Head id="features-title" title="From a web address to a clear next step">
          Four steps, repeated every week. Your own numbers appear once your site is measured.
        </Head>
        <Demo />
      </section>
      <section className="tp-section" aria-labelledby="start-title">
        <Head id="start-title" title="The questions behind your score">
          Choose a trade and a city. Kyro reads every answer for your name.
        </Head>
        <FirstQuestions>{null}</FirstQuestions>
      </section>
      <Pricing catalog={catalog} />
      <Guides />
      <Faq catalog={catalog} />
      <About />
    </>
  );
}

/** Porcelain: the first screen is a device. Its keys choose the questions on its display. */
export async function Porcelain() {
  const catalog = await publicCatalog();
  return (
    <>
      <section className="po-hero">
        <h1>
          Know if AI <Switch /> recommends you
        </h1>
        <div>
          <p>{LEAD}</p>
        </div>
        <Tilt className="po-console">
          <FirstQuestions>
            <span className="po-knob" aria-hidden="true">
              <i />
            </span>
          </FirstQuestions>
          <div className="po-foot">
            <Address id="hero-url" />
            <Trial catalog={catalog} />
          </div>
        </Tilt>
      </section>
      <section id="features" className="tp-section" aria-labelledby="features-title">
        <Head id="features-title" title="From a web address to a clear next step">
          Four steps, repeated every week. Your own numbers appear once your site is measured.
        </Head>
        <Demo />
      </section>
      <Pricing catalog={catalog} />
      <Faq catalog={catalog} />
      <Guides />
      <About />
    </>
  );
}
