import type { ComponentProps } from "react";

import { ChangesSummary } from "@/app/results/view";
import {
  type AccountRights,
  type AccuracyClaim,
  api,
  type Brand,
  type Catalog,
  type ChangeResults,
  type EngineScore,
  type CompetitorList,
  type OptTask,
  type GoogleStatus,
  type GoogleSummary,
  type Result,
  type ShareOfVoice,
  type SiteReadiness,
  type Visibility,
} from "@/lib/api";
import { type Lock, lockFor } from "@/lib/locks";

import { GoogleSection } from "./google";
import type { DashboardView, Rival } from "./view";

/** The periods of the Google cards and graphs. The server refuses any other. */
export const PERIODS = [7, 30, 90] as const;
export type Period = (typeof PERIODS)[number];

export type Dashboard = {
  props: ComponentProps<typeof DashboardView>;
  /** There are Google numbers, so choosing their period makes sense. */
  hasPeriod: boolean;
  /** The plan that has the PDF report, when this one does not. */
  reportLock: Lock | null;
  /** Something is still being measured or checked: the page reloads itself. */
  busy: boolean;
};

/** Businesses that share your searches when a search data provider names them; else your own list. */
const rivalsOf = (list: CompetitorList & { search_rivals?: Rival[] }): Rival[] =>
  list.search_rivals ?? list.competitors;

/** This week's probes: the questions, the engines, and every run including re-runs. */
function probesOf(results: Result[]) {
  return {
    runs: results.length,
    questions: new Set(results.map((r) => r.prompt_id)).size,
    engines: new Set(results.map((r) => r.engine)).size,
  };
}

/** The dashboard's data, shared by the dashboard and its print report (FR-8.1, FR-8.3). */
export async function loadDashboard(brand: Brand, days: Period = 30): Promise<Dashboard> {
  const path = `/brands/${brand.id}`;
  const [
    scores,
    results,
    readiness,
    rights,
    catalog,
    google,
    summary,
    changes,
    visibility,
    sov,
    claims,
    tasks,
    competitors,
  ] = await Promise.all([
    api<EngineScore[]>("GET", `${path}/scores`),
    api<Result[]>("GET", `${path}/results`),
    api<SiteReadiness>("GET", `${path}/readiness`),
    api<AccountRights>("GET", "/account/entitlements"),
    api<Catalog>("GET", "/plans"),
    api<GoogleStatus>("GET", `${path}/google`),
    api<GoogleSummary>("GET", `${path}/google/summary?days=${days}`),
    api<ChangeResults>("GET", `${path}/change-results`),
    api<Visibility>("GET", `${path}/visibility`),
    api<ShareOfVoice>("GET", `${path}/sov`),
    api<AccuracyClaim[]>("GET", `${path}/claims`),
    api<OptTask[]>("GET", `${path}/opt-tasks`),
    api<CompetitorList>("GET", `${path}/competitors`),
  ]);
  // The server decides (402); the page mirrors it with the plan that unlocks Google data.
  const googleLock =
    !summary.ok && summary.status === 402 && rights.ok && catalog.ok
      ? lockFor(catalog.data.plans, rights.data.features, "google_data")
      : null;
  const reportLock =
    rights.ok && catalog.ok
      ? lockFor(catalog.data.plans, rights.data.features, "pdf_report")
      : null;
  // The scored answers of every engine that was asked, in the plan's order. Re-runs are shown in AI
  // Queries.
  const order = rights.ok ? rights.data.engines : [];
  const rank = (engine: string) => (order.includes(engine) ? order.indexOf(engine) : order.length);
  const asked = scores.ok ? [...scores.data].sort((a, b) => rank(a.engine) - rank(b.engine)) : [];
  const measuring = asked.some(({ progress }) => progress.waiting > progress.lost);
  const checking =
    !readiness.ok &&
    readiness.status === 404 &&
    (brand.crawl?.status === "succeeded" || brand.crawl?.status === "partial");
  const googleProps = {
    status: google.ok ? google.data : ("error" as const),
    summary: summary.ok ? summary.data : googleLock ? null : ("error" as const),
    lock: googleLock,
  };
  return {
    busy: measuring || checking,
    reportLock,
    hasPeriod: summary.ok && Boolean(summary.data.ga4 ?? summary.data.gsc),
    props: {
      brand,
      scores: scores.ok ? asked : "error",
      visibility: visibility.ok ? visibility.data : "error",
      sov: sov.ok ? sov.data : sov.status === 402 ? null : "error",
      contradicted: claims.ok
        ? claims.data.filter((claim) => claim.verdict === "contradicted").length
        : 0,
      results: results.ok ? results.data.filter((r) => r.run_no === 1) : "error",
      engines: asked.map((score) => ({ id: score.engine, name: score.engine_name })),
      probes: results.ok ? probesOf(results.data) : null,
      tasks: tasks.ok ? tasks.data : [],
      competitors: competitors.ok ? rivalsOf(competitors.data) : [],
      weekly: rights.ok ? rights.data.features.weekly_probing === true : null,
      readiness: readiness.ok
        ? readiness.data
        : readiness.status !== 404
          ? "error"
          : checking
            ? "checking"
            : null,
      googleCards: <GoogleSection part="cards" {...googleProps} />,
      googleChannels: <GoogleSection part="channels" {...googleProps} />,
      googleDetails: <GoogleSection part="details" {...googleProps} />,
      changes: (
        <ChangesSummary
          results={changes.ok ? changes.data : changes.status === 402 ? null : "error"}
        />
      ),
    },
  };
}
