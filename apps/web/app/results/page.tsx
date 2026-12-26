import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { LockedPage } from "@/components/locks";
import { preloadShell, Shell } from "@/components/shell";
import {
  type AccountRights,
  api,
  type Brand,
  type Catalog,
  type ChangeResults,
  type GoogleSummary,
  preload,
} from "@/lib/api";
import { chooseBrand } from "@/lib/brand";
import { lockFor } from "@/lib/locks";

import { ResultsView } from "./view";

export const metadata: Metadata = { title: "Results · Kyro" };

/** S-16 Results (FR-8.8, BR-36). The API decides the lock and every verdict. */
export default async function ResultsPage() {
  preloadShell();
  const brands = await api<Brand[]>("GET", "/brands");
  const brand = brands.ok ? await chooseBrand(brands.data) : undefined;
  if (brands.ok && (!brand?.name || !brand.category)) redirect("/setup");
  if (!brand) return <Shell current="results">{null}</Shell>;
  preload(`/brands/${brand.id}/change-results`);
  const [rights, catalog] = await Promise.all([
    api<AccountRights>("GET", "/account/entitlements"),
    api<Catalog>("GET", "/plans"),
  ]);
  const features = rights.ok ? rights.data.features : {};
  const plans = catalog.ok ? catalog.data.plans : [];
  const lock = rights.ok ? lockFor(plans, features, "results") : null;
  if (lock)
    return (
      <Shell brand={brand} current="results">
        <LockedPage
          title="Results"
          lock={lock}
          points={[
            "A verdict for each change: Helped, Unclear or Too early",
            "Compared with pages you left alone, in the same weeks",
            "The band around every result",
          ]}
        >
          See whether each change you made moved AI mentions, compared with similar pages you left
          unchanged.
        </LockedPage>
      </Shell>
    );
  const [results, google] = await Promise.all([
    api<ChangeResults>("GET", `/brands/${brand.id}/change-results`),
    api<GoogleSummary>("GET", `/brands/${brand.id}/google/summary?days=30`),
  ]);
  return (
    <Shell brand={brand} current="results">
      <ResultsView
        results={results.ok ? results.data : "error"}
        google={google.ok ? google.data : null}
      />
    </Shell>
  );
}
