import Link from "next/link";
import { SectionHead } from "@/components/section-head";
import type { NewPages } from "@/lib/api";
import type { Lock } from "@/lib/locks";

import styles from "./competitors.module.css";
import { CoverPage } from "./forms";
import { Icon } from "@/components/icon";

export type NewPagesData = NewPages | Lock | "error";

const day = (iso: string | null) =>
  iso
    ? new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" })
    : null;

/** FR-3.5 (S-7, Pro): pages added to competitors' sitemaps, found by the daily diff. */
export function NewPagesSection({ brand, data }: { brand: string; data: NewPagesData }) {
  const badge =
    data === "error" ? "–" : "name" in data ? <Icon name="lock" size={14} /> : data.pages.length;
  return (
    <details className="card" open data-section id="new-pages">
      <SectionHead
        title="New competitor pages"
        badge={badge}
        sub="From the daily sitemap check · Pro"
      />
      <div className={styles.body}>
        {data === "error" ? (
          <p className="note error">We could not load this section. Reload the page.</p>
        ) : "name" in data ? (
          <p className="muted">
            New competitor page alerts start on {data.name ?? "a paid plan"}.{" "}
            <Link href="/settings?tab=billing">See plans</Link>
          </p>
        ) : (
          <Body brand={brand} data={data} />
        )}
      </div>
    </details>
  );
}

function Body({ brand, data }: { brand: string; data: NewPages }) {
  const skipped = data.sitemaps.filter((s) => s.status === "skipped");
  const checked = data.sitemaps.some((s) => s.status === "succeeded");
  return (
    <>
      {data.sitemaps.length === 0 ? (
        <p className="muted">Add a competitor to watch its new pages.</p>
      ) : data.pages.length > 0 ? (
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th scope="col">Date</th>
                <th scope="col">Competitor</th>
                <th scope="col">Page title</th>
                <th scope="col">Action</th>
              </tr>
            </thead>
            <tbody>
              {data.pages.map((p) => (
                <tr key={p.url}>
                  <td>{day(p.first_seen_at)}</td>
                  <td>{p.competitor}</td>
                  <td className={styles.url} title={p.url}>
                    <a href={p.url} target="_blank" rel="noopener noreferrer">
                      {p.topic ?? p.url}
                    </a>
                  </td>
                  <td>
                    {p.topic ? (
                      <CoverPage brand={brand} url={p.url} topic={p.topic} />
                    ) : (
                      <span className="muted">No topic in the address</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : checked ? (
        <p className="muted">
          No new pages in the last 30 days. The first check records the pages that already exist, so
          only pages added after it appear here.
        </p>
      ) : (
        <p className="muted">Not checked yet. Kyro reads each competitor’s sitemap once a day.</p>
      )}
      {skipped.length > 0 && (
        <ul className="muted">
          {skipped.map((s) => (
            <li key={s.competitor}>
              {s.competitor}: {s.reason ?? "Its sitemap could not be read."}
            </li>
          ))}
        </ul>
      )}
      <p className="muted">A new page is not proof that AI assistants will cite it.</p>
    </>
  );
}
