import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { publicCatalog, publicMethod } from "@/lib/api";
import { DOCS, docBySlug, NO_GUARANTEE } from "@/lib/docs";

import { Blocks } from "../../blocks";
import { TryIt } from "../../blog/cards";
import styles from "../../public.module.css";
import { DocsNav } from "../nav";

export const dynamicParams = false; // An unknown page is the 404 page.
export const generateStaticParams = () => DOCS.map((d) => ({ slug: d.slug }));

export async function generateMetadata({ params }: PageProps<"/docs/[slug]">): Promise<Metadata> {
  const doc = docBySlug((await params).slug);
  return {
    title: `${doc?.title ?? "Documentation"} · Kyro documentation`,
    description: doc?.about,
  };
}

/** One Documentation page (S-2, FR-9.5). Numbers come from the configuration at request time. */
export default async function DocPage({ params }: PageProps<"/docs/[slug]">) {
  const { slug } = await params;
  const doc = docBySlug(slug);
  if (!doc) notFound();
  const [catalog, method] = await Promise.all([publicCatalog(), publicMethod()]);
  const at = DOCS.indexOf(doc);
  const before = DOCS[at - 1];
  const after = DOCS[at + 1];
  return (
    <div className={styles.docs}>
      <DocsNav current={doc.slug} />
      <article className={styles.page}>
        <p className={styles.over}>{doc.group}</p>
        <h1>{doc.title}</h1>
        <p className={styles.about}>{doc.about}</p>
        <Blocks blocks={doc.body({ catalog, method })} />
        <p className={styles.statement}>{NO_GUARANTEE}</p>
        <nav className={styles.pager} aria-label="Previous and next">
          {before ? <Link href={`/docs/${before.slug}`}>← {before.title}</Link> : <span />}
          {after && (
            <Link className={styles.next} href={`/docs/${after.slug}`}>
              {after.title} →
            </Link>
          )}
        </nav>
        <TryIt title="Ready to try it on your site?" />
      </article>
    </div>
  );
}
