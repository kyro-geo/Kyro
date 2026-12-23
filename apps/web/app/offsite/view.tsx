import type { ReactNode } from "react";

import type { Brand, CitationGaps } from "@/lib/api";
import { ENGINE_NAMES } from "@/lib/competitors";

import { CollapseAll, GapStatus } from "./forms";
import styles from "./offsite.module.css";

type Loaded<T> = T | "error";
export type OffsiteProps = {
  brand: Brand;
  gaps: Loaded<CitationGaps>;
};

export const STATUS: Record<string, string> = {
  open: "Open",
  in_progress: "In progress",
  done: "Done",
  verified: "Verified",
};
const KIND: Record<string, string> = {
  directory: "Directory",
  review: "Review site",
  media: "Media",
  video: "Video",
};
const PRIORITY: Record<string, string> = { high: "High", medium: "Medium", low: "Low" };
const failed = <p className="note error">We could not load this section. Reload the page.</p>;
const day = (iso: string | null | undefined) =>
  iso
    ? new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" })
    : null;
const engines = (ids: string[]) => ids.map((e) => ENGINE_NAMES[e] ?? e).join(", ");

export function Section(props: {
  id: string;
  title: string;
  sub: string;
  badge?: ReactNode;
  children: ReactNode;
}) {
  return (
    <details className="card" open data-section id={props.id}>
      <summary className={styles.summary}>
        <h2>{props.title}</h2>
        {props.badge !== undefined && <span className="tag">{props.badge}</span>}
        <span className="muted">{props.sub}</span>
      </summary>
      <div className={styles.body}>{props.children}</div>
    </details>
  );
}

/** S-11 Off-Site (FR-7.1 to FR-7.9). Built only from citations in Kyro's stored answers. */
export function OffsiteView(props: OffsiteProps) {
  const { gaps } = props;
  const asOf = gaps !== "error" ? day(gaps.data_as_of) : null;
  return (
    <div className={styles.page}>
      <div className="row">
        <div>
          <h1>Off-Site</h1>
          <p className="muted">
            Based on sources AI cited in the latest probes ·{" "}
            {asOf ? `data as of ${asOf}` : "not measured yet"} · citation-only mode
          </p>
        </div>
        <div className="push">
          <CollapseAll />
        </div>
      </div>
      <section className="card" aria-labelledby="tracked">
        <h2 id="tracked">How Off-Site results are tracked</h2>
        <p className="muted">
          Kyro never submits, posts or sends anything for you. It tracks each action as before and
          after only, since similar sources cannot be held out, and labels the result as an
          experiment and weaker evidence.
        </p>
      </section>
      <GapsSection {...props} />
    </div>
  );
}

function GapsSection({ brand, gaps }: OffsiteProps) {
  const head = {
    id: "gaps",
    title: "Citation gaps",
    sub: "Sources AI cites for competitors but not for you",
  };
  if (gaps === "error") return <Section {...head}>{failed}</Section>;
  const open = gaps.rows.filter((r) => r.current && r.status === "open").length;
  if (gaps.week === null)
    return (
      <Section {...head} badge={0}>
        <p className="muted">Not measured yet. Citation gaps appear after the first AI answers.</p>
      </Section>
    );
  return (
    <Section {...head} badge={open}>
      {gaps.rows.length === 0 ? (
        <p className="muted">
          No citation gaps in the latest {gaps.tracked_answers} answers: no directory, review site,
          media or video page is cited for another business and not for you.
        </p>
      ) : (
        <div className={styles.scroll}>
          <table>
            <thead>
              <tr>
                <th scope="col">Source</th>
                <th scope="col">Type</th>
                <th scope="col">Cited for</th>
                <th scope="col">Prompts affected</th>
                <th scope="col">Engines</th>
                <th scope="col">Priority</th>
                <th scope="col">Status</th>
                <th scope="col">Action</th>
              </tr>
            </thead>
            <tbody>
              {gaps.rows.map((g) => (
                <tr key={g.source}>
                  <td>
                    <b>{g.example_title ?? g.source}</b>
                    <div className="muted">{g.source}</div>
                  </td>
                  <td>{g.kind ? KIND[g.kind] : "–"}</td>
                  <td>{g.cited_for.join(", ") || "–"}</td>
                  <td>
                    {g.current
                      ? `${g.prompts_affected} of ${gaps.tracked_answers} answers`
                      : "Not a gap this week"}
                  </td>
                  <td>{engines(g.engines) || "–"}</td>
                  <td>{g.current ? PRIORITY[g.priority] : "–"}</td>
                  <td>
                    <span className="tag">{STATUS[g.status]}</span>
                    {g.status === "done" && <div className="muted">No visible change yet</div>}
                  </td>
                  <td>
                    <GapStatus brand={brand.id} source={g.source} status={g.status} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {gaps.more_locked > 0 && (
        <p className="note info">
          <span aria-hidden="true">🔒 </span>
          {gaps.more_locked} more citation {gaps.more_locked === 1 ? "gap" : "gaps"} and drafting
          start on a paid plan. <a href="/settings?tab=billing">See plans</a>
        </p>
      )}
    </Section>
  );
}
