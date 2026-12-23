import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { loadDashboard } from "@/app/dashboard/data";
import { DashboardView } from "@/app/dashboard/view";
import { LockedPage } from "@/components/locks";
import { Shell } from "@/components/shell";
import { type AccountRights, api, type Brand, type Catalog, type Report } from "@/lib/api";
import { chooseBrand } from "@/lib/brand";
import { lockFor } from "@/lib/locks";

import { PrintButton } from "./print-button";
import styles from "./report.module.css";

export const metadata: Metadata = { title: "Report", robots: { index: false, follow: false } };

const day = (iso: string) =>
  new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" });

/** FR-8.3: the dashboard on a print page, saved as a PDF by the browser. White label on Agency
 * removes Kyro's name; asked for on another plan, the server answers 402 and the standard report
 * is shown with a note (FT-44, D-097). */
export default async function ReportPage({
  searchParams,
}: {
  searchParams: Promise<{ white_label?: string }>;
}) {
  const brands = await api<Brand[]>("GET", "/brands");
  const brand = brands.ok ? await chooseBrand(brands.data) : undefined;
  if (brands.ok && (!brand?.name || !brand.category)) redirect("/setup");
  if (!brand) return <Shell current="dashboard">{null}</Shell>;
  const asked = (await searchParams).white_label === "1";
  const path = `/brands/${brand.id}`;
  let gate = await api<Report>("GET", `${path}/report${asked ? "?white_label=true" : ""}`);
  let refusedWhiteLabel = false;
  if (asked && !gate.ok && gate.status === 402) {
    refusedWhiteLabel = true;
    gate = await api<Report>("GET", `${path}/report`);
  }
  if (!gate.ok) {
    const [rights, catalog] = await Promise.all([
      api<AccountRights>("GET", "/account/entitlements"),
      api<Catalog>("GET", "/plans"),
    ]);
    const lock =
      gate.status === 402 && rights.ok && catalog.ok
        ? lockFor(catalog.data.plans, rights.data.features, "pdf_report")
        : null;
    return (
      <Shell brand={brand} current="dashboard">
        {lock ? (
          <LockedPage title="PDF report" lock={lock}>
            Export your dashboard as a PDF to share with your team or clients.
          </LockedPage>
        ) : (
          <p className="note error" role="alert">
            {gate.problem.message}
          </p>
        )}
      </Shell>
    );
  }
  const report = gate.data;
  const { props, scores } = await loadDashboard(brand);
  const title = props.brand.name ?? brand.domain;
  return (
    <main className={styles.page}>
      <div className={`row ${styles.toolbar}`}>
        <a href="/dashboard">Back to the dashboard</a>
        <div className="push row">
          {report.white_label_available &&
            (report.white_label ? (
              <a href="/report">Show Kyro’s name</a>
            ) : (
              <a href="/report?white_label=1">White label</a>
            ))}
          <PrintButton />
        </div>
      </div>
      {refusedWhiteLabel && (
        <p className={`note ${styles.toolbar}`} role="status">
          White label is on the Agency plan. This is the standard report.{" "}
          <a href="/settings?tab=billing">See plans</a>
        </p>
      )}
      <header className={styles.cover}>
        <p className="muted">AI visibility report · {day(report.generated_at)}</p>
        <h1>
          {title} ({brand.domain})
        </h1>
        {!report.white_label && <p className="muted">Prepared with Kyro</p>}
      </header>
      {scores !== "error" && scores.length > 0 && (
        <section className="card" aria-labelledby="engines">
          <h2 id="engines">Measured Score per engine</h2>
          <table className={styles.scores}>
            <thead>
              <tr>
                <th scope="col">Engine</th>
                <th scope="col">Answers that name you</th>
                <th scope="col">95% range</th>
              </tr>
            </thead>
            <tbody>
              {scores.map((s) => (
                <tr key={s.engine}>
                  <td>{s.engine_name}</td>
                  <td>
                    {s.measured == null
                      ? "Not measured yet"
                      : `${Math.round(s.measured)}% (${s.mentions} of ${s.answers})`}
                  </td>
                  <td>
                    {s.low == null || s.high == null
                      ? "–"
                      : `${Math.round(s.low)}–${Math.round(s.high)}%`}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}
      <DashboardView {...props} title="Dashboard" />
      <p className="muted">
        Scores come from the official engine APIs, which can answer differently from the consumer
        apps. Every number is a stored measurement with its range; nothing here promises a ranking
        or traffic.
        {!report.white_label && " Made with Kyro."}
      </p>
    </main>
  );
}
