import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { ARTICLES, articleBySlug } from "@/lib/articles";

import { Blocks, published } from "../../blocks";
import styles from "../../public.module.css";
import { ArticleCards } from "../cards";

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
  const more = ARTICLES.filter((a) => a.slug !== article.slug).slice(0, 3);
  return (
    <>
      <article className={styles.page}>
        <p>
          <Link href="/blog">← All articles</Link>
        </p>
        <p className={styles.meta}>{article.category}</p>
        <h1>{article.title}</h1>
        <p className={styles.meta}>
          {published(article.published)} · {article.minutes} min read · By the Kyro team
        </p>
        <Blocks blocks={article.body} />
        <p className={styles.note}>
          See what AI says about your business. <Link href="/signup">Create a free account</Link>;
          no card needed.
        </p>
      </article>
      <section className={styles.spread} aria-labelledby="more-title">
        <h2 id="more-title">Keep reading</h2>
        <ArticleCards articles={more} />
      </section>
    </>
  );
}
