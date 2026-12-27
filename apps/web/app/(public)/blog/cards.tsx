import Link from "next/link";

import { ARTICLES, minutes, type Article } from "@/lib/articles";

import { published } from "../blocks";
import styles from "../public.module.css";
import { Picture } from "./pictures";

/** Each article keeps its drawing and one of three backgrounds, wherever its card appears. */
export function Art({ article, tag = false }: { article: Article; tag?: boolean }) {
  const tone = ["deep", "warm", "quiet"][ARTICLES.indexOf(article) % 3] ?? "deep";
  return (
    <span className={`${styles.art} ${styles[tone]}`}>
      {tag && <span className={styles.category}>{article.category}</span>}
      <Picture slug={article.slug} />
    </span>
  );
}

/** `lead` shows the first article large, with the others beside it. */
export function ArticleCards({ articles, lead }: { articles: Article[]; lead?: boolean }) {
  return (
    <ul className={`${styles.cards} ${lead ? styles.lead : ""}`} aria-label="Articles">
      {articles.map((a) => (
        <li key={a.slug}>
          <Link href={`/blog/${a.slug}`}>
            <Art article={a} tag />
            <span className={styles.words}>
              <span className={styles.meta}>
                {published(a.published)} · {minutes(a)} min read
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

/** The best article of the list, which comes first, across the whole width. */
export function Featured({ article }: { article: Article }) {
  return (
    <Link href={`/blog/${article.slug}`} className={styles.featured}>
      <Art article={article} />
      <span className={styles.words}>
        <span className={styles.over}>Featured · {article.category}</span>
        <strong>{article.title}</strong>
        <span className={styles.excerpt}>{article.excerpt}</span>
        <span className={styles.meta}>
          {published(article.published)} · {minutes(article)} min read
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
      <Link href="/signup">Check my business</Link>
    </aside>
  );
}
