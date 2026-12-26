import Link from "next/link";
import { SectionHead } from "@/components/section-head";
import { StatusTag } from "@/components/tags";
import type { Keywords } from "@/lib/api";
import type { Lock } from "@/lib/locks";

import styles from "./competitors.module.css";
import { MarkDone, OptimizeKeyword } from "./forms";
import { Icon } from "@/components/icon";

export type KeywordTable = Keywords | Lock | "error";

const day = (iso: string | null) =>
  iso
    ? new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" })
    : null;

const HEAD = {
  opportunity: {
    id: "keyword-opportunities",
    title: "Keyword opportunities",
    sub: "High-priority keywords and gaps for on-page content",
    param: "o",
  },
  improvement: {
    id: "keyword-improvement",
    title: "Keyword improvement",
    sub: "Keywords where your domain doesn’t appear in the top results",
    param: "i",
  },
} as const;

/** Why a table is empty, in the customer's words. Never a placeholder number (BR-42). */
function Empty({ table }: { table: Keywords }) {
  switch (table.state) {
    case "provider_off":
      return (
        <p className="muted">
          Not available yet. Keyword estimates need a search data provider that Kyro has not
          switched on, so this section shows nothing rather than guesses.
        </p>
      );
    case "country_not_covered":
      return <p className="muted">Keyword estimates are not available for your country yet.</p>;
    case "not_fetched":
      return (
        <p className="muted">
          Not fetched yet. Kyro gets keyword estimates for you and your competitors once a week.
        </p>
      );
    case "connect_search_console":
      return (
        <p className="muted">
          This table uses your own Search Console data.{" "}
          <Link href="/settings?tab=connections">Connect Search Console</Link>
        </p>
      );
    default:
      return (
        <p className="muted">
          {table.total === 0 && table.kind === "opportunity"
            ? "No keyword where a competitor ranks in Google’s top 20 and you don’t."
            : "No search below the first page in the last 28 days."}
        </p>
      );
  }
}

/** FR-3.6 and FR-3.7 (S-7): estimates are labelled as estimates, with their source and date. */
export function KeywordSection({
  brand,
  kind,
  table,
  analyzed,
  top,
  q,
}: {
  brand: string;
  kind: "opportunity" | "improvement";
  table: KeywordTable;
  analyzed: string[];
  top: number | null;
  q: string;
}) {
  const head = HEAD[kind];
  const badge =
    table === "error" ? (
      "–"
    ) : "name" in table ? (
      <Icon name="lock" size={14} />
    ) : table.state === "ready" ? (
      `${table.total} ${table.total === 1 ? "keyword" : "keywords"}`
    ) : (
      "–"
    );
  return (
    <details className="card" open data-section id={head.id}>
      <SectionHead title={head.title} badge={badge} sub={head.sub} />
      <div className={styles.body}>
        {table === "error" ? (
          <p className="note error">We could not load this section. Reload the page.</p>
        ) : "name" in table ? (
          <p className="muted">
            Keyword tables start on {table.name ?? "a paid plan"}.{" "}
            <Link href="/settings?tab=billing">See plans</Link>
          </p>
        ) : table.state !== "ready" ? (
          <Empty table={table} />
        ) : (
          <>
            {kind === "opportunity" && analyzed.length > 0 && (
              <p className="muted">Analyzed competitors: {analyzed.join(", ")}</p>
            )}
            <Filters id={head.id} param={head.param} total={table.total} top={top} q={q} />
            {table.rows.length === 0 ? (
              q ? (
                <p className="muted">No keyword matches “{q}”.</p>
              ) : (
                <Empty table={table} />
              )
            ) : (
              <Rows brand={brand} kind={kind} table={table} />
            )}
          </>
        )}
      </div>
    </details>
  );
}

/** Tabs All (n), Top 20 and Top 10, and the search box (FR-3.6, FR-3.7). Plain links and a GET
 * form, so they work without JavaScript. */
function Filters(props: {
  id: string;
  param: string;
  total: number;
  top: number | null;
  q: string;
}) {
  const href = (top: number | null) => {
    const query = new URLSearchParams();
    if (top) query.set(`${props.param}_top`, String(top));
    if (props.q) query.set(`${props.param}_q`, props.q);
    const text = query.toString();
    return `/competitors${text ? `?${text}` : ""}#${props.id}`;
  };
  return (
    <div className="row">
      {[null, 20, 10].map((n) => (
        <a
          key={n ?? "all"}
          href={href(n)}
          className="button pill"
          aria-current={props.top === n ? "page" : undefined}
        >
          {n ? `Top ${n}` : `All (${props.total})`}
        </a>
      ))}
      <form className="push" method="get" action={`/competitors#${props.id}`} role="search">
        <label className="hidden-text" htmlFor={`${props.id}-q`}>
          Search keywords or competitors
        </label>
        <input
          id={`${props.id}-q`}
          name={`${props.param}_q`}
          defaultValue={props.q}
          placeholder="Search keywords or competitors…"
          maxLength={100}
        />
        {props.top && <input type="hidden" name={`${props.param}_top`} value={props.top} />}
      </form>
    </div>
  );
}

function Rows({
  brand,
  kind,
  table,
}: {
  brand: string;
  kind: "opportunity" | "improvement";
  table: Keywords;
}) {
  const opportunity = kind === "opportunity";
  return (
    <>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Keyword</th>
              <th scope="col">Volume{table.estimate && " (estimate)"}</th>
              {opportunity ? (
                <>
                  <th scope="col">Intent</th>
                  <th scope="col">Competitor</th>
                  <th scope="col">Their position</th>
                </>
              ) : (
                <>
                  <th scope="col">Current position</th>
                </>
              )}
              <th scope="col">Action</th>
            </tr>
          </thead>
          <tbody>
            {table.rows.map((r) => (
              <tr key={r.keyword}>
                <td>
                  <strong>{r.keyword}</strong>
                </td>
                <td>{r.volume === null ? "Not available" : r.volume.toLocaleString("en-US")}</td>
                {opportunity ? (
                  <>
                    <td>{r.intent ?? "–"}</td>
                    <td>{r.competitor}</td>
                    <td>#{r.their_position}</td>
                  </>
                ) : (
                  <>
                    <td>
                      <span className="tag warning" title={r.url ?? undefined}>
                        {r.our_position === null ? "Not ranking" : `#${Math.round(r.our_position)}`}
                      </span>
                    </td>
                  </>
                )}
                <td>
                  {r.task_id && r.status && r.status !== "open" ? (
                    <div className="row">
                      <StatusTag status={r.status} />
                      {r.status !== "verified" && (
                        <MarkDone
                          brand={brand}
                          task={r.task_id}
                          topic={r.keyword}
                          done={r.status === "done"}
                        />
                      )}
                    </div>
                  ) : (
                    <OptimizeKeyword brand={brand} kind={kind} keyword={r.keyword} />
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {table.locked > 0 && (
        <p className="note">
          <Icon name="lock" size={15} /> {table.locked} more{" "}
          {table.locked === 1 ? "keyword" : "keywords"}: your plan shows {table.plan_limit}.{" "}
          <Link href="/settings?tab=billing">See plans</Link>
        </p>
      )}
      <p className="muted">
        Showing {table.rows.length} of {table.total} · {table.source}
        {table.data_as_of ? ` Data as of ${day(table.data_as_of)}.` : ""}
      </p>
    </>
  );
}
