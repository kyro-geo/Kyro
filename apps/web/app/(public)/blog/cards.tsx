import Image from "next/image";
import Link from "next/link";

import { minutes, type Article } from "@/lib/articles";

import { published } from "../blocks";
import styles from "../public.module.css";

/** The cover of an article (D-137). Its title always stands beside it, so it has no text alternative. */
export function Art({ article, wide = false }: { article: Article; wide?: boolean }) {
  return (
    <Image
      className={styles.art}
      src={`/blog/${article.slug}.webp`}
      alt=""
      width={1600}
      height={900}
      sizes={wide ? "(max-width: 900px) 100vw, 720px" : "(max-width: 900px) 100vw, 400px"}
      preload={wide}
    />
  );
}

export function ArticleCards({ articles }: { articles: Article[] }) {
  return (
    <ul className={styles.cards} aria-label="Articles">
      {articles.map((a) => (
        <li key={a.slug}>
          <Link href={`/blog/${a.slug}`}>
            <Art article={a} />
            <span className={styles.words}>
              <span className={styles.over}>{a.category}</span>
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
      <Art article={article} wide />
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
