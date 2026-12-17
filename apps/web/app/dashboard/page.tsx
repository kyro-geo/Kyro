import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { Refresh } from "@/components/refresh";
import { Shell } from "@/components/shell";
import { api, type Brand, type EngineScore, type Result, type SiteReadiness } from "@/lib/api";

import { DashboardView } from "./view";

export const metadata: Metadata = { title: "Dashboard · Kyro" };

export default async function DashboardPage() {
  const brands = await api<Brand[]>("GET", "/brands");
  if (!brands.ok) return <Unavailable message={brands.problem.message} />;
  const brand = brands.data[0];
  if (!brand?.name || !brand.category) redirect("/setup");

  const path = `/brands/${brand.id}`;
  const [scores, results, readiness] = await Promise.all([
    api<EngineScore[]>("GET", `${path}/scores`),
    api<Result[]>("GET", `${path}/results`),
    api<SiteReadiness>("GET", `${path}/readiness`),
  ]);
  const score = scores.ok ? scores.data[0] : undefined;
  const progress = score?.progress;
  const measuring = progress !== undefined && progress.waiting > progress.lost;
  const checking =
    !readiness.ok &&
    readiness.status === 404 &&
    (brand.crawl?.status === "succeeded" || brand.crawl?.status === "partial");
  return (
    <Shell brand={brand} current="dashboard">
      {(measuring || checking) && <Refresh seconds={5} />}
      <DashboardView
        brand={brand}
        score={scores.ok ? (score ?? null) : "error"}
        results={results.ok ? results.data : "error"}
        readiness={
          readiness.ok
            ? readiness.data
            : readiness.status !== 404
              ? "error"
              : checking
                ? "checking"
                : null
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
