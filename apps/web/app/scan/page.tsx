import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { Refresh } from "@/components/refresh";
import { preloadShell, Shell } from "@/components/shell";
import { api, type Brand, type SiteReadiness } from "@/lib/api";
import { chooseBrand } from "@/lib/brand";

import { ScanView } from "./view";

export const metadata: Metadata = { title: "Website Scan · Kyro" };

export default async function ScanPage() {
  preloadShell();
  const brands = await api<Brand[]>("GET", "/brands");
  const brand = brands.ok ? await chooseBrand(brands.data) : undefined;
  if (brands.ok && !brand) redirect("/setup");
  if (!brand) return <Shell current="scan">{null}</Shell>;
  const readiness = await api<SiteReadiness>("GET", `/brands/${brand.id}/readiness`);
  const scanning = brand.crawl?.status === "queued" || brand.crawl?.status === "running";
  return (
    <Shell brand={brand} current="scan">
      {scanning && <Refresh seconds={5} />}
      <ScanView
        brand={brand}
        scanning={scanning}
        readiness={readiness.ok ? readiness.data : readiness.status === 404 ? null : "error"}
      />
    </Shell>
  );
}
