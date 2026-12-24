import Link from "next/link";

import { ARTICLES, type Article } from "@/lib/articles";

import { published } from "../blocks";
import styles from "../public.module.css";

/** Each article keeps one of the prototype's three colour sets, wherever its card appears. */
export function Art({ article, tag = false }: { article: Article; tag?: boolean }) {
  const tone = ["violet", "amber", "green"][ARTICLES.indexOf(article) % 3] ?? "violet";
  return (
    <span className={`${styles.art} ${styles[tone]}`}>
      {tag && <span className={styles.category}>{article.category}</span>}
    </span>
  );
}

export function ArticleCards({ articles }: { articles: Article[] }) {
  return (
    <ul className={styles.cards} aria-label="Articles">
      {articles.map((a) => (
        <li key={a.slug}>
          <Link href={`/blog/${a.slug}`}>
            <Art article={a} tag />
            <span className={styles.words}>
              <span className={styles.meta}>
                {published(a.published)} · {a.minutes} min read
              </span>
              <strong>{a.title}</strong>
              <span className={styles.excerpt}>{a.excerpt}</span>
              <span className={styles.more}>Read article →</span>
            </span>
          </Link>
        </li>
      ))}
    </ul>
  );
}

/** The newest article of the list, across the whole width. */
export function Featured({ article }: { article: Article }) {
  return (
    <Link href={`/blog/${article.slug}`} className={styles.featured}>
      <Art article={article} />
      <span className={styles.words}>
        <span className={styles.over}>Featured · {article.category}</span>
        <strong>{article.title}</strong>
        <span className={styles.excerpt}>{article.excerpt}</span>
        <span className={styles.meta}>
          {published(article.published)} · {article.minutes} min read
        </span>
        <span className={styles.more}>Read article →</span>
      </span>
    </Link>
  );
}

export function TryIt({ title }: { title: string }) {
  return (
    <aside className={styles.tryit}>
      <p>
        <strong>{title}</strong>
        The Free plan needs no card.
      </p>
      <Link href="/signup">Analyze my website</Link>
    </aside>
  );
}
