import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { Shell } from "@/components/shell";
import { api, type Brand } from "@/lib/api";

export const metadata: Metadata = { title: "Blog Writer · Kyro" };

/**
 * Where Optimize on a topic gap leads (FR-3.8). Blog Writer itself comes after launch (CLAUDE.md
 * Section 5); until then this page says the task is saved, so the routing is honest.
 */
export default async function BlogWriterPage({
  searchParams,
}: {
  searchParams: Promise<{ topic?: string }>;
}) {
  const brands = await api<Brand[]>("GET", "/brands");
  const brand = brands.ok ? brands.data[0] : undefined;
  if (brands.ok && (!brand?.name || !brand.category)) redirect("/setup");
  const { topic } = await searchParams;
  return (
    <Shell brand={brand} current="competitors">
      <section className="card" aria-labelledby="blog-title">
        <span className="tag">Coming after launch</span>
        <h1 id="blog-title">Blog Writer</h1>
        {topic ? (
          <p>
            Saved as a task, In progress: <strong>{topic.slice(0, 200)}</strong>.
          </p>
        ) : null}
        <p className="muted">
          Blog Writer is not open yet. When it is, your saved topics are waiting here with the
          competitor pages that cover them. Until then, the task keeps its status on the Competitors
          page, where you can mark it done.
        </p>
        <a className="button" href="/competitors#gaps">
          Back to Competitors
        </a>
      </section>
    </Shell>
  );
}
