import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { Refresh } from "@/components/refresh";
import { Shell } from "@/components/shell";
import { api, type Brand } from "@/lib/api";
import { chooseBrand } from "@/lib/brand";

import { loadDashboard } from "./data";
import { DashboardView } from "./view";

export const metadata: Metadata = { title: "Dashboard · Kyro" };

export default async function DashboardPage() {
  const brands = await api<Brand[]>("GET", "/brands");
  if (!brands.ok) return <Unavailable message={brands.problem.message} />;
  const brand = await chooseBrand(brands.data);
  if (!brand?.name || !brand.category) redirect("/setup");
  const { props, busy } = await loadDashboard(brand);
  return (
    <Shell brand={brand} current="dashboard">
      {busy && <Refresh seconds={5} />}
      <DashboardView
        {...props}
        actions={
          <a className="button" href="/report">
            Export PDF
          </a>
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
