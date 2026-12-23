import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { Refresh } from "@/components/refresh";
import { Shell } from "@/components/shell";
import {
  type AccountRights,
  api,
  type Brand,
  type Catalog,
  type ChangeResults,
  type EngineScore,
  type GoogleStatus,
  type GoogleSummary,
  type Result,
  type SiteReadiness,
} from "@/lib/api";
import { chooseBrand } from "@/lib/brand";

import { lockFor } from "@/lib/locks";

import { ChangesSummary } from "@/app/results/view";

import { GoogleSection } from "./google";
import { DashboardView } from "./view";

export const metadata: Metadata = { title: "Dashboard · Kyro" };

/** Who runs each engine's official API, for the note on where answers come from. */
const PROVIDERS: Record<string, string> = {
  chatgpt: "OpenAI",
  gemini: "Google",
  perplexity: "Perplexity",
  claude: "Anthropic",
};

export default async function DashboardPage() {
  const brands = await api<Brand[]>("GET", "/brands");
  if (!brands.ok) return <Unavailable message={brands.problem.message} />;
  const brand = await chooseBrand(brands.data);
  if (!brand?.name || !brand.category) redirect("/setup");

  const path = `/brands/${brand.id}`;
  const [scores, results, readiness, rights, catalog, google, summary, changes] = await Promise.all(
    [
      api<EngineScore[]>("GET", `${path}/scores`),
      api<Result[]>("GET", `${path}/results`),
      api<SiteReadiness>("GET", `${path}/readiness`),
      api<AccountRights>("GET", "/account/entitlements"),
      api<Catalog>("GET", "/plans"),
      api<GoogleStatus>("GET", `${path}/google`),
      api<GoogleSummary>("GET", `${path}/google/summary`),
      api<ChangeResults>("GET", `${path}/change-results`),
    ],
  );
  // The server decides (402); the page mirrors it with the plan that unlocks Google data.
  const googleLock =
    !summary.ok && summary.status === 402 && rights.ok && catalog.ok
      ? lockFor(catalog.data.plans, rights.data.features, "google_data")
      : null;
  // One engine here, the first of the plan's that has a score; the full list with its engine
  // filter is AI Queries. Re-runs are shown there too: the dashboard shows the scored answers.
  const order = rights.ok ? rights.data.engines : [];
  const rank = (engine: string) => (order.includes(engine) ? order.indexOf(engine) : order.length);
  const score = scores.ok
    ? [...scores.data].sort((a, b) => rank(a.engine) - rank(b.engine))[0]
    : undefined;
  const engine = score
    ? { name: score.engine_name, provider: PROVIDERS[score.engine] ?? score.engine_name }
    : null;
  const progress = score?.progress;
  const measuring = progress !== undefined && progress.waiting > progress.lost;
  const checking =
    !readiness.ok &&
    readiness.status === 404 &&
    (brand.crawl?.status === "succeeded" || brand.crawl?.status === "partial");
  const googleProps = {
    status: google.ok ? google.data : ("error" as const),
    summary: summary.ok ? summary.data : googleLock ? null : ("error" as const),
    lock: googleLock,
  };
  return (
    <Shell brand={brand} current="dashboard">
      {(measuring || checking) && <Refresh seconds={5} />}
      <DashboardView
        brand={brand}
        score={scores.ok ? (score ?? null) : "error"}
        results={
          results.ok
            ? results.data.filter((r) => r.engine === score?.engine && r.run_no === 1)
            : "error"
        }
        engine={engine}
        weekly={rights.ok ? rights.data.features.weekly_probing === true : null}
        readiness={
          readiness.ok
            ? readiness.data
            : readiness.status !== 404
              ? "error"
              : checking
                ? "checking"
                : null
        }
        googleCards={<GoogleSection part="cards" {...googleProps} />}
        googleDetails={<GoogleSection part="details" {...googleProps} />}
        changes={
          <ChangesSummary
            results={changes.ok ? changes.data : changes.status === 402 ? null : "error"}
          />
        }
      />
    </Shell>
  );
}

function Unavailable({ message }: { message: string }) {
  return (
    <main style={{ maxWidth: 560, margin: "0 auto", padding: "48px 16px" }}>
      <h1>Your dashboard is not available</h1>
      <p className="note error" role="alert">
        {message}
      </p>
      <p>
        <a className="button" href="/dashboard">
          Try again
        </a>
      </p>
    </main>
  );
}
