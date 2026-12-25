import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { Refresh } from "@/components/refresh";
import { preloadShell, Shell } from "@/components/shell";
import {
  type AccountRights,
  type AccuracyClaim,
  api,
  type Brand,
  type Catalog,
  type QuestionList,
  type Result,
  type SpotCheck,
  type Usage,
} from "@/lib/api";
import { chooseBrand } from "@/lib/brand";
import type { Lock } from "@/lib/locks";

import { QueriesView } from "./view";

export const metadata: Metadata = { title: "AI Queries · Kyro" };

export default async function QueriesPage({
  searchParams,
}: {
  searchParams: Promise<{ engine?: string }>;
}) {
  preloadShell();
  const brands = await api<Brand[]>("GET", "/brands");
  const brand = brands.ok ? await chooseBrand(brands.data) : undefined;
  if (brands.ok && (!brand?.name || !brand.category)) redirect("/setup");
  if (!brand) return <Shell current="queries">{null}</Shell>;
  const path = `/brands/${brand.id}`;
  const [results, questions, checks, rights, catalog, usage, claims] = await Promise.all([
    api<Result[]>("GET", `${path}/results`),
    api<QuestionList>("GET", `${path}/prompts`),
    api<SpotCheck[]>("GET", `${path}/spot-checks`),
    api<AccountRights>("GET", "/account/entitlements"),
    api<Catalog>("GET", "/plans"),
    api<Usage>("GET", "/account/usage"),
    api<AccuracyClaim[]>("GET", `${path}/claims`),
  ]);
  const engines = rights.ok ? rights.data.engines : [];
  const { engine } = await searchParams;
  // FR-2.12: Free sees a one-time snapshot; pins and spot-checks need a plan where it is "full".
  const full = rights.ok && rights.data.features.ai_queries === "full";
  const needed = catalog.ok
    ? [...catalog.data.plans]
        .sort((a, b) => a.rank - b.rank)
        .find((p) => p.features.ai_queries === "full")
    : undefined;
  const lock: Lock | null = full ? null : { id: needed?.id ?? null, name: needed?.name ?? null };
  const meter = usage.ok ? usage.data.spot_checks : null;
  const waiting =
    (results.ok && results.data.some((r) => r.status === "queued" || r.status === "running")) ||
    (checks.ok && checks.data.some((c) => c.results.some((r) => r.status === "queued")));
  return (
    <Shell brand={brand} current="queries">
      {waiting && <Refresh seconds={10} />}
      <QueriesView
        brand={brand}
        results={results.ok ? results.data : "error"}
        questions={questions.ok ? questions.data : "error"}
        checks={checks.ok ? checks.data : "error"}
        claims={claims.ok ? claims.data : "error"}
        engines={engines.filter((e) => !results.ok || results.data.some((r) => r.engine === e))}
        engine={engine && engines.includes(engine) ? engine : null}
        lock={lock}
        left={meter && meter.limit !== null ? Math.max(0, meter.limit - meter.used) : null}
        idempotencyKey={crypto.randomUUID()}
      />
    </Shell>
  );
}
