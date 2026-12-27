import type { OffsiteChanges, OffsiteSummary } from "@/lib/api";

import styles from "./offsite.module.css";
import { failed, Section } from "./section";

const KIND: Record<string, string> = {
  reddit: "Reddit thread",
  forum: "Forum",
  directory: "Directory",
  review: "Review site",
  media: "Media",
  video: "Video",
};

/** FR-7.5: from the same stored data as the sections below. */
export function SummaryStrip({
  summary,
  hidden,
}: {
  summary: OffsiteSummary | "error";
  /** The answers are older than the plan's history: a zero would be untrue (D-139). */
  hidden: boolean;
}) {
  if (summary === "error") return <section className="card">{failed}</section>;
  return (
    <section className="cols-3" aria-label="Off-Site summary">
      <div className="card kpi">
        <strong>{hidden ? "–" : summary.gaps_open}</strong>
        <span className="muted">citation gaps open</span>
      </div>
      <div className="card kpi">
        <strong>{hidden ? "–" : summary.threads_cited}</strong>
        <span className="muted">Reddit threads cited by AI</span>
      </div>
      <div className="card kpi">
        <strong>{summary.percent_done === null ? "–" : `${summary.percent_done}%`}</strong>
        <span className="muted">
          {summary.percent_done === null ? "no actions yet" : "actions done or verified"}
        </span>
      </div>
    </section>
  );
}

/** FR-7.9, FT-90: new and lost cited sources between the last two weekly sets. */
export function ChangesSection({ changes }: { changes: OffsiteChanges | "error" }) {
  const head = {
    id: "changes",
    title: "Weekly changes",
    sub: "Since last week, from probe history",
  };
  if (changes === "error") return <Section {...head}>{failed}</Section>;
  if (changes.previous_week === null)
    return (
      <Section {...head}>
        <p className="muted">Changes appear after the second week of AI answers.</p>
      </Section>
    );
  const list = (title: string, rows: OffsiteChanges["new"]) => (
    <div>
      <h3>{title}</h3>
      {rows.length === 0 ? (
        <p className="muted">None.</p>
      ) : (
        <ul>
          {rows.map((c) => (
            <li key={c.key}>
              <a href={c.url} target="_blank" rel="noopener noreferrer nofollow">
                {c.title ?? c.key}
              </a>{" "}
              <span className="muted">· {KIND[c.kind] ?? c.kind}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
  return (
    <Section {...head} badge={changes.new.length + changes.lost.length}>
      <div className={styles.two}>
        {list("New cited", changes.new)}
        {list("No longer cited", changes.lost)}
      </div>
    </Section>
  );
}
