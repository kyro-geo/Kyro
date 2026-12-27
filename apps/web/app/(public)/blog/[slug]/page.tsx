import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { ARTICLES, articleBySlug, minutes, related } from "@/lib/articles";

import { anchor, Blocks, published } from "../../blocks";
import styles from "../../public.module.css";
import { Art, ArticleCards, TryIt } from "../cards";
import { Contents } from "../contents";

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
  const headings = article.body
    .filter((block) => block.startsWith("h:"))
    .map((block) => ({ id: anchor(block.slice(2)), text: block.slice(2) }));
  if (article.sources) headings.push({ id: "sources", text: "Sources" });
  return (
    <>
      <article className={styles.article}>
        <header className={styles.opening}>
          <div>
            <p>
              <Link href="/blog">← All articles</Link>
            </p>
            <p className={styles.over}>{article.category}</p>
            <h1>{article.title}</h1>
            <p className={styles.lead}>{article.excerpt}</p>
            <p className={styles.meta}>
              By the Kyro team · {published(article.published)} · {minutes(article)} min read
            </p>
          </div>
          <Art article={article} wide />
        </header>
        <Contents headings={headings} />
        <div className={styles.text}>
          <Blocks blocks={article.body} />
          {article.sources && (
            <section className={styles.sources} aria-labelledby="sources">
              <h2 id="sources">Sources</h2>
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
            </section>
          )}
        </div>
        <TryIt title="See what AI says about your business" />
      </article>
      <section className={styles.keep} aria-labelledby="more-title">
        <h2 id="more-title">Keep reading</h2>
        <ArticleCards articles={related(article)} />
      </section>
    </>
  );
}
