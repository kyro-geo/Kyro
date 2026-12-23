import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { Shell } from "@/components/shell";
import { api, type Brand, type CitationGaps } from "@/lib/api";

import { OffsiteView } from "./view";

export const metadata: Metadata = { title: "Off-Site · Kyro" };

/** S-11 Off-Site (FR-7.1 to FR-7.9). The API decides every lock and every number. */
export default async function OffsitePage() {
  const brands = await api<Brand[]>("GET", "/brands");
  const brand = brands.ok ? brands.data[0] : undefined;
  if (brands.ok && (!brand?.name || !brand.category)) redirect("/setup");
  if (!brand) return <Shell current="offsite">{null}</Shell>;
  const path = `/brands/${brand.id}/offsite`;
  const gaps = await api<CitationGaps>("GET", `${path}/gaps`);
  return (
    <Shell brand={brand} current="offsite">
      <OffsiteView brand={brand} gaps={gaps.ok ? gaps.data : "error"} />
    </Shell>
  );
}
