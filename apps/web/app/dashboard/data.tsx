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
  type GoogleStatus,
  type GoogleSummary,
  type Result,
  type ShareOfVoice,
  type SiteReadiness,
  type Visibility,
} from "@/lib/api";
import { lockFor } from "@/lib/locks";

import { GoogleSection } from "./google";
import type { DashboardView } from "./view";

/** The periods of the Google cards and graphs. The server refuses any other. */
export const PERIODS = [7, 30, 90] as const;
export type Period = (typeof PERIODS)[number];

export type Dashboard = {
  props: ComponentProps<typeof DashboardView>;
  /** There are Google numbers, so choosing their period makes sense. */
  hasPeriod: boolean;
  /** Something is still being measured or checked: the page reloads itself. */
  busy: boolean;
};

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
  ]);
  // The server decides (402); the page mirrors it with the plan that unlocks Google data.
  const googleLock =
    !summary.ok && summary.status === 402 && rights.ok && catalog.ok
      ? lockFor(catalog.data.plans, rights.data.features, "google_data")
      : null;
  // The answers of one engine here, the first of the plan's that was asked; the full list with its
  // engine filter is AI Queries. Re-runs are shown there too: these are the scored answers.
  const order = rights.ok ? rights.data.engines : [];
  const rank = (engine: string) => (order.includes(engine) ? order.indexOf(engine) : order.length);
  const asked = scores.ok ? [...scores.data].sort((a, b) => rank(a.engine) - rank(b.engine)) : [];
  const first = asked[0];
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
    hasPeriod: summary.ok && Boolean(summary.data.ga4 ?? summary.data.gsc),
    props: {
      brand,
      scores: scores.ok ? asked : "error",
      visibility: visibility.ok ? visibility.data : "error",
      sov: sov.ok ? sov.data : sov.status === 402 ? null : "error",
      contradicted: claims.ok
        ? claims.data.filter((claim) => claim.verdict === "contradicted").length
        : 0,
      results: results.ok
        ? results.data.filter((r) => r.engine === first?.engine && r.run_no === 1)
        : "error",
      engine: first ? { name: first.engine_name } : null,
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
