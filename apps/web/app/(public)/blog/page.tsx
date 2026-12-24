import type { Metadata } from "next";
import Link from "next/link";

import { ARTICLES, CATEGORIES } from "@/lib/articles";

import styles from "../public.module.css";
import { ArticleCards, Featured } from "./cards";

export const metadata: Metadata = {
  title: "Learn GEO · Kyro blog",
  description:
    "Plain-language guides on generative engine optimization, structured data and measuring AI visibility.",
};

const READING = [
  {
    source: "arXiv",
    title: "GEO: Generative Engine Optimization",
    note: "The research paper that introduced the term and tested ways to be cited in generative answers.",
    url: "https://arxiv.org/abs/2311.09735",
  },
  {
    source: "Google Search Central",
    title: "Introduction to structured data markup",
    note: "Official guide to JSON-LD and how structured data is read.",
    url: "https://developers.google.com/search/docs/appearance/structured-data/intro-structured-data",
  },
  {
    source: "schema.org",
    title: "Getting started with schema.org",
    note: "The open vocabulary behind Organization, FAQPage, Article and more.",
    url: "https://schema.org/docs/gs.html",
  },
  {
    source: "Wikipedia",
    title: "Binomial proportion confidence interval",
    note: "Background on the Wilson interval used for Kyro's confidence bands.",
    url: "https://en.wikipedia.org/wiki/Binomial_proportion_confidence_interval",
  },
];

/** The Learn GEO blog (FR-9.7): articles with date and reading time, filtered by category. */
export default async function BlogPage({ searchParams }: PageProps<"/blog">) {
  const { category } = await searchParams;
  const chosen = CATEGORIES.includes(String(category)) ? String(category) : "All";
  const shown = ARTICLES.filter((a) => chosen === "All" || a.category === chosen);
  const [first, ...rest] = shown;
  return (
    <div className={styles.spread}>
      <header className={styles.intro}>
        <span className={styles.badge}>Kyro blog</span>
        <h1>Learn how AI search picks its answers</h1>
        <p>
          Guides on generative engine optimization, structured data and measuring AI visibility.
          Written by the Kyro team, with sources you can check.
        </p>
      </header>
      <nav className={styles.chips} aria-label="Categories">
        {CATEGORIES.map((c) => (
          <Link
            key={c}
            href={c === "All" ? "/blog" : `/blog?category=${encodeURIComponent(c)}`}
            className="button pill"
            aria-current={c === chosen ? "page" : undefined}
          >
            {c}
          </Link>
        ))}
      </nav>
      {first && <Featured article={first} />}
      <ArticleCards articles={rest} />
      <section className={styles.reading} aria-labelledby="reading-title">
        <p className={styles.over}>Further reading</p>
        <h2 id="reading-title">Sources we learn from</h2>
        <p>
          Open research and official documentation we link to rather than copy. Each opens the
          original page in a new tab.
        </p>
        <ul>
          {READING.map((r) => (
            <li key={r.url}>
              <a href={r.url} target="_blank" rel="noopener noreferrer">
                <span className={styles.over}>{r.source}</span>
                <strong>{r.title}</strong>
                <span className={styles.excerpt}>{r.note}</span>
                <span className={styles.more}>
                  Open ↗<span className="hidden-text"> in a new tab</span>
                </span>
              </a>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}
