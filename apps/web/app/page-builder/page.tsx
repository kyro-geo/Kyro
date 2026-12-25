import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { LockedPage } from "@/components/locks";
import { Refresh } from "@/components/refresh";
import { preloadShell, Shell } from "@/components/shell";
import {
  type AccountRights,
  api,
  type Brand,
  type Catalog,
  type PageBatch,
  type PagePatterns,
  type PagePreview,
  type PagesJob,
  type PageTemplate,
  type PatternObservation,
} from "@/lib/api";
import { chooseBrand } from "@/lib/brand";
import { lockFor } from "@/lib/locks";

import { PageBuilderView } from "./view";

export const metadata: Metadata = { title: "Page Builder · Kyro" };

const UUID = /^[0-9a-f-]{36}$/;
const value = <T,>(reply: { ok: true; data: T } | { ok: false } | null) =>
  reply && reply.ok ? reply.data : null;

/**
 * S-10 Page Builder (FR-6.1 to FR-6.8). Free sees the lock page; Starter sees the patterns with
 * the template locked; Pro and Agency build. The API decides every lock, check and number.
 */
export default async function PageBuilderPage({
  searchParams,
}: {
  searchParams: Promise<{ template?: string; batch?: string; job?: string }>;
}) {
  preloadShell();
  const brands = await api<Brand[]>("GET", "/brands");
  const brand = brands.ok ? await chooseBrand(brands.data) : undefined;
  if (brands.ok && (!brand?.name || !brand.category)) redirect("/setup");
  if (!brand) return <Shell current="pages">{null}</Shell>;
  const path = `/brands/${brand.id}/page-builder`;
  const asked = await searchParams;
  const pick = (raw?: string) => (raw && UUID.test(raw) ? raw : undefined);
  const [rights, catalog] = await Promise.all([
    api<AccountRights>("GET", "/account/entitlements"),
    api<Catalog>("GET", "/plans"),
  ]);
  const features = rights.ok ? rights.data.features : {};
  const plans = catalog.ok ? catalog.data.plans : [];
  const lock = rights.ok ? lockFor(plans, features, "page_builder") : null;
  if (rights.ok && rights.data.plan.id === "free" && lock)
    return (
      <Shell brand={brand} current="pages">
        <LockedPage
          title="Page Builder"
          lock={lock}
          points={[
            "One template and a table of real local facts",
            "Thin and near-identical pages are found before you export",
            "Files to publish yourself. Kyro never publishes for you",
          ]}
        >
          Build service and area pages from your own facts, with free checks for thin and
          near-identical pages before any credit is used.
        </LockedPage>
      </Shell>
    );
  const patterns = await api<PagePatterns>("GET", `${path}/patterns`);
  const templateId = lock ? undefined : pick(asked.template);
  const template = templateId
    ? value(await api<PageTemplate>("GET", `${path}/templates/${templateId}`))
    : null;
  const batchId = template
    ? (pick(asked.batch) ?? template.latest_batch_id ?? undefined)
    : undefined;
  const jobId = pick(asked.job);
  const [batch, job, preview, observed] = await Promise.all([
    batchId ? api<PageBatch>("GET", `${path}/batches/${batchId}`) : null,
    jobId ? api<PagesJob>("GET", `${path}/jobs/${jobId}`) : null,
    batchId ? api<PagePreview>("GET", `${path}/batches/${batchId}/preview`) : null,
    template ? api<PatternObservation>("GET", `${path}/templates/${template.id}/measure`) : null,
  ]);
  const found = value(batch);
  const running = value(job);
  const working =
    found?.status === "checking" ||
    found?.status === "generating" ||
    running?.status === "queued" ||
    running?.status === "running";
  return (
    <Shell brand={brand} current="pages">
      {working && <Refresh seconds={5} />}
      <PageBuilderView
        brand={brand}
        patterns={patterns.ok ? patterns.data : "error"}
        lock={lock}
        exportLock={rights.ok ? lockFor(plans, features, "export") : null}
        template={template}
        batch={found}
        job={running}
        preview={value(preview)}
        observed={value(observed)}
      />
    </Shell>
  );
}
