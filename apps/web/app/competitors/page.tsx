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
  type CompetitorList,
  type Keywords,
  type NewPages,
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
  searchParams: Promise<{
    engine?: string;
    completed?: string;
    o_top?: string;
    o_q?: string;
    i_top?: string;
    i_q?: string;
  }>;
}) {
  preloadShell();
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
        <LockedPage
          title="Competitors"
          lock={sovLock}
          points={[
            "Share of Voice with a weekly trend and 95% bands",
            "Questions where they appear and you don’t",
            "Keyword tables, and tasks sent to Improve Pages or Blog Writer",
          ]}
        >
          See who AI names instead of you, where they win, and the topics they cover that you don’t.
          Your Free snapshot already lists the businesses AI named in AI Queries.
        </LockedPage>
      </Shell>
    );
  const { engine: asked, completed, ...asks } = await searchParams;
  // Only Top 20 and Top 10 are offered; anything else shows all rows.
  const topOf = (value?: string) => (value === "20" ? 20 : value === "10" ? 10 : null);
  const filters = {
    o_top: topOf(asks.o_top),
    o_q: (asks.o_q ?? "").slice(0, 100),
    i_top: topOf(asks.i_top),
    i_q: (asks.i_q ?? "").slice(0, 100),
  };
  const keywordPath = (kind: string, top: number | null, q: string) => {
    const query = new URLSearchParams({ kind });
    if (top) query.set("top", String(top));
    if (q) query.set("q", q);
    return `${path}/keywords?${query.toString()}`;
  };
  const engine = asked && /^[a-z]+$/.test(asked) ? asked : "all";
  const path = `/brands/${brand.id}`;
  const query = engine === "all" ? "" : `?engine=${engine}`;
  const gapsLock = rights.ok ? lockFor(plans, features, "topic_gaps") : null;
  const pagesLock = rights.ok ? lockFor(plans, features, "new_competitor_pages") : null;
  const [competitors, sov, wins, gaps, opportunity, improvement, newPages] = await Promise.all([
    api<CompetitorList>("GET", `${path}/competitors`),
    api<ShareOfVoice>("GET", `${path}/sov${query}`),
    api<WhereTheyWin>("GET", `${path}/where-they-win${query}`),
    gapsLock ? Promise.resolve(null) : api<TopicGaps>("GET", `${path}/topic-gaps`),
    api<Keywords>("GET", keywordPath("opportunity", filters.o_top, filters.o_q)),
    api<Keywords>("GET", keywordPath("improvement", filters.i_top, filters.i_q)),
    pagesLock ? Promise.resolve(null) : api<NewPages>("GET", `${path}/new-competitor-pages`),
  ]);
  // A 402 is the plan's lock: the first plan that shows keyword rows (FR-3.6).
  const rowsLock = () => {
    const plan = [...plans]
      .sort((a, b) => a.rank - b.rank)
      .find((p) => (p.limits as Record<string, number | null>).keyword_rows !== 0);
    return plan ? { id: plan.id, name: plan.name } : { id: null, name: null };
  };
  const table = (reply: typeof opportunity) =>
    reply.ok ? reply.data : reply.status === 402 ? rowsLock() : ("error" as const);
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
        newPages={pagesLock ?? (newPages?.ok ? newPages.data : "error")}
        keywords={{
          opportunity: table(opportunity),
          improvement: table(improvement),
          filters,
        }}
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
