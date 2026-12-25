import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { preloadShell, Shell } from "@/components/shell";
import {
  api,
  type Brand,
  type CitationGaps,
  type OffsiteAllowance,
  type RedditPanel,
  type Reviews,
  type OffsiteSummary,
  type OffsiteChanges,
} from "@/lib/api";
import { chooseBrand } from "@/lib/brand";

import { OffsiteView } from "./view";

export const metadata: Metadata = { title: "Off-Site · Kyro" };

/** S-11 Off-Site (FR-7.1 to FR-7.9). The API decides every lock and every number. */
export default async function OffsitePage({
  searchParams,
}: {
  searchParams: Promise<{ gap?: string; thread?: string; review?: string }>;
}) {
  preloadShell();
  const brands = await api<Brand[]>("GET", "/brands");
  const brand = brands.ok ? await chooseBrand(brands.data) : undefined;
  if (brands.ok && (!brand?.name || !brand.category)) redirect("/setup");
  if (!brand) return <Shell current="offsite">{null}</Shell>;
  const path = `/brands/${brand.id}/offsite`;
  const [gaps, allowance, reddit, reviews, summary, changes] = await Promise.all([
    api<CitationGaps>("GET", `${path}/gaps`),
    api<OffsiteAllowance>("GET", `${path}/allowance`),
    api<RedditPanel>("GET", `${path}/reddit`),
    api<Reviews>("GET", `${path}/reviews`),
    api<OffsiteSummary>("GET", `${path}/summary`),
    api<OffsiteChanges>("GET", `${path}/changes`),
  ]);
  const { gap, thread, review } = await searchParams;
  // The server refuses every draft on a plan with no Off-Site drafts (BR-46); the page mirrors it.
  const draftLock =
    allowance.ok && allowance.data.drafts_limit === 0
      ? { id: allowance.data.required_plan, name: allowance.data.required_plan_name }
      : null;
  return (
    <Shell brand={brand} current="offsite">
      <OffsiteView
        brand={brand}
        gaps={gaps.ok ? gaps.data : "error"}
        allowance={allowance.ok ? allowance.data : "error"}
        reddit={reddit.ok ? reddit.data : "error"}
        reviews={reviews.ok ? reviews.data : "error"}
        summary={summary.ok ? summary.data : "error"}
        changes={changes.ok ? changes.data : "error"}
        review={review}
        open={gap}
        thread={thread}
        draftLock={draftLock}
      />
    </Shell>
  );
}
