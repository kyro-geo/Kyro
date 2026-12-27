import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { ARTICLES, articleBySlug, minutes, related } from "@/lib/articles";

import { Blocks, published } from "../../blocks";
import styles from "../../public.module.css";
import { Art, ArticleCards, TryIt } from "../cards";

export const dynamicParams = false; // An unknown article is the 404 page (FR-9.7).
export const generateStaticParams = () => ARTICLES.map((a) => ({ slug: a.slug }));

export async function generateMetadata({ params }: PageProps<"/blog/[slug]">): Promise<Metadata> {
  const article = articleBySlug((await params).slug);
  return article
    ? { title: `${article.title} · Kyro blog`, description: article.excerpt }
    : { title: "Kyro blog" };
}

export default async function ArticlePage({ params }: PageProps<"/blog/[slug]">) {
  const article = articleBySlug((await params).slug);
  if (!article) notFound();
  return (
    <>
      <article className={styles.page}>
        <p>
          <Link href="/blog">← All articles</Link>
        </p>
        <p className={styles.over}>{article.category}</p>
        <h1>{article.title}</h1>
        <p className={styles.meta}>
          {published(article.published)} · {minutes(article)} min read · By the Kyro team
        </p>
        <Art article={article} wide />
        <Blocks blocks={article.body} />
        {article.sources && (
          <>
            <h2>Sources</h2>
            <ul>
              {article.sources.map((s) => (
                <li key={s.url}>
                  <a href={s.url} target="_blank" rel="noopener noreferrer">
                    {s.name}
                    <span className="hidden-text"> (opens in a new tab)</span>
                  </a>
                </li>
              ))}
            </ul>
          </>
        )}
        <TryIt title="See what AI says about your business" />
      </article>
      <section className={styles.spread} aria-labelledby="more-title">
        <h2 id="more-title">Keep reading</h2>
        <ArticleCards articles={related(article)} />
      </section>
    </>
  );
}
