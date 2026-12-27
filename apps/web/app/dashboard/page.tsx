import Link from "next/link";
import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { LockedButton } from "@/components/locks";
import { Pending } from "@/components/pending";
import { Refresh } from "@/components/refresh";
import { preloadShell, Shell } from "@/components/shell";
import { api, type Brand } from "@/lib/api";
import { chooseBrand } from "@/lib/brand";

import styles from "./dashboard.module.css";
import { loadDashboard, PERIODS, type Period } from "./data";
import { DashboardView } from "./view";

export const metadata: Metadata = { title: "Dashboard · Kyro" };

const words = (days: Period) => `Last ${days} days`;

/** The prototype's period menu. It changes the Google cards and graphs: everything that Kyro
 * measures itself is weekly. */
function PeriodMenu({ days }: { days: Period }) {
  return (
    <details className={styles.period} data-menu>
      <summary className="button">
        {words(days)} <span aria-hidden="true">▾</span>
      </summary>
      <ul>
        {PERIODS.map((one) => (
          <li key={one}>
            <Link
              href={one === 30 ? "/dashboard" : `/dashboard?days=${one}`}
              aria-current={one === days ? "true" : undefined}
            >
              {words(one)}
              <Pending />
            </Link>
          </li>
        ))}
        <li className="muted">For your Google data. Scores are weekly.</li>
        <li>
          <Link href="/report">Export PDF</Link>
        </li>
      </ul>
    </details>
  );
}

export default async function DashboardPage({ searchParams }: PageProps<"/dashboard">) {
  preloadShell();
  const asked = Number((await searchParams).days);
  const days = PERIODS.find((one) => one === asked) ?? 30;
  const brands = await api<Brand[]>("GET", "/brands");
  if (!brands.ok) return <Unavailable message={brands.problem.message} />;
  const brand = await chooseBrand(brands.data);
  if (!brand?.name || !brand.category) redirect("/setup");
  const { props, busy, hasPeriod, reportLock } = await loadDashboard(brand, days);
  return (
    <Shell brand={brand} current="dashboard">
      {busy && <Refresh seconds={15} />}
      {brand.status === "active" && !brand.setup_finished && (
        <p className="note info">
          Your setup is not finished yet. <Link href="/setup">Finish setup</Link>
        </p>
      )}
      <DashboardView
        {...props}
        actions={
          hasPeriod ? (
            <PeriodMenu days={days} />
          ) : reportLock ? (
            <LockedButton lock={reportLock}>Export PDF</LockedButton>
          ) : (
            <Link className="button" href="/report">
              Export PDF
            </Link>
          )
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
        <Link className="button" href="/dashboard">
          Try again
        </Link>
      </p>
    </main>
  );
}
