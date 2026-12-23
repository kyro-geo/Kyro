import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { LockedPage } from "@/components/locks";
import { Refresh } from "@/components/refresh";
import { Shell } from "@/components/shell";
import {
  type AccountRights,
  api,
  type Brand,
  type Catalog,
  type CompetitorList,
  type ShareOfVoice,
  type TopicGaps,
  type WhereTheyWin,
} from "@/lib/api";
import { chooseBrand } from "@/lib/brand";
import { lockFor } from "@/lib/locks";

import { CompetitorsView } from "./view";

export const metadata: Metadata = { title: "Competitors · Kyro" };

/** S-7 Competitors (FR-3.1 to FR-3.9). The API decides every lock and every number. */
export default async function CompetitorsPage({
  searchParams,
}: {
  searchParams: Promise<{ engine?: string; completed?: string }>;
}) {
  const brands = await api<Brand[]>("GET", "/brands");
  const brand = brands.ok ? await chooseBrand(brands.data) : undefined;
  if (brands.ok && (!brand?.name || !brand.category)) redirect("/setup");
  if (!brand) return <Shell current="competitors">{null}</Shell>;
  const [rights, catalog] = await Promise.all([
    api<AccountRights>("GET", "/account/entitlements"),
    api<Catalog>("GET", "/plans"),
  ]);
  const features = rights.ok ? rights.data.features : {};
  const plans = catalog.ok ? catalog.data.plans : [];
  const sovLock = rights.ok ? lockFor(plans, features, "share_of_voice") : null;
  if (sovLock)
    return (
      <Shell brand={brand} current="competitors">
        <LockedPage title="Competitors" lock={sovLock}>
          See who AI names instead of you, where they win, and the topics they cover that you don’t.
          Your Free snapshot already lists the businesses AI named in AI Queries.
        </LockedPage>
      </Shell>
    );
  const { engine: asked, completed } = await searchParams;
  const engine = asked && /^[a-z]+$/.test(asked) ? asked : "all";
  const path = `/brands/${brand.id}`;
  const query = engine === "all" ? "" : `?engine=${engine}`;
  const gapsLock = rights.ok ? lockFor(plans, features, "topic_gaps") : null;
  const [competitors, sov, wins, gaps] = await Promise.all([
    api<CompetitorList>("GET", `${path}/competitors`),
    api<ShareOfVoice>("GET", `${path}/sov${query}`),
    api<WhereTheyWin>("GET", `${path}/where-they-win${query}`),
    gapsLock ? Promise.resolve(null) : api<TopicGaps>("GET", `${path}/topic-gaps`),
  ]);
  if (!sov.ok && sov.status === 404 && engine !== "all") redirect("/competitors");
  const reading =
    competitors.ok &&
    competitors.data.competitors.some(
      (c) => c.crawl?.status === "queued" || c.crawl?.status === "running",
    );
  return (
    <Shell brand={brand} current="competitors">
      {reading && <Refresh seconds={15} />}
      <CompetitorsView
        brand={brand}
        planName={rights.ok ? rights.data.plan.name : ""}
        competitors={competitors.ok ? competitors.data : "error"}
        sov={sov.ok ? sov.data : "error"}
        wins={wins.ok ? wins.data : "error"}
        gaps={gapsLock ?? (gaps?.ok ? gaps.data : "error")}
        engine={engine}
        showCompleted={completed === "1"}
        keys={{
          competitors: crypto.randomUUID(),
          voice: crypto.randomUUID(),
          gaps: crypto.randomUUID(),
        }}
      />
    </Shell>
  );
}
