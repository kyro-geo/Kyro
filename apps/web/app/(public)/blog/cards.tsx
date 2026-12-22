import Link from "next/link";

import type { Article } from "@/lib/articles";

import { published } from "../blocks";
import styles from "../public.module.css";

export function ArticleCards({ articles }: { articles: Article[] }) {
  return (
    <ul className={styles.cards} aria-label="Articles">
      {articles.map((a) => (
        <li key={a.slug}>
          <Link href={`/blog/${a.slug}`}>
            <span className={styles.meta}>
              {a.category} · {published(a.published)} · {a.minutes} min read
            </span>
            <strong>{a.title}</strong>
            <span>{a.excerpt}</span>
          </Link>
        </li>
      ))}
    </ul>
  );
}
