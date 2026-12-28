import type { CrawlStatus } from "@/lib/api";

import styles from "./setup.module.css";

const STAGES = ["starting", "reading", "understanding", "saving"] as const;
const NAMES = {
  starting: "Opening your site and checking robots.txt",
  reading: "Reading your pages",
  understanding: "Understanding the content",
  saving: "Saving what we found",
};
/** The bar at the end of each stage, from how long the stages take. */
const ENDS = { starting: 2, reading: 30, understanding: 90, saving: 99 };

/** What a running scan is doing now (D-145). Without a report, for example while it waits for the
 * worker, every step is still to come. */
export function ScanProgress({ crawl }: { crawl: CrawlStatus }) {
  const now = crawl.progress;
  const current = now ? STAGES.indexOf(now.stage) : -1;
  const share = now && now.total > 0 ? Math.min(1, now.done / now.total) : 0;
  const before = STAGES[current - 1];
  const start = before ? ENDS[before] : 0;
  const percent = now ? Math.round(start + (ENDS[now.stage] - start) * share) : 0;
  const counted = now && now.total > 0 ? detail(now) : null;
  return (
    <>
      <p className="muted" role="status">
        {now
          ? `Step ${current + 1} of ${STAGES.length}: ${NAMES[now.stage]}.`
          : crawl.status === "queued"
            ? "Waiting to start…"
            : "Working…"}
      </p>
      {now ? (
        <div className={styles.progress}>
          <progress max={100} value={percent} aria-label="Scan progress" />
          <span>{percent}%</span>
        </div>
      ) : (
        <div className={styles.working} aria-hidden="true">
          <span />
        </div>
      )}
      <ol className={styles.stages}>
        {STAGES.map((stage, index) => {
          const state = index < current ? "done" : index === current ? "now" : "next";
          return (
            <li key={stage} className={state === "next" ? "muted" : undefined}>
              <span aria-hidden="true">{{ done: "✓", now: "…", next: "○" }[state]}</span>{" "}
              {state === "now" ? <strong>{NAMES[stage]}</strong> : NAMES[stage]}{" "}
              <span className="muted">
                {state === "done" ? "done" : state === "now" && counted}
              </span>
            </li>
          );
        })}
      </ol>
      {now?.stage === "reading" && now.page && (
        <p className={`muted ${styles.page_now}`}>
          Last page read: <span dir="ltr">{now.page}</span>
        </p>
      )}
    </>
  );
}

function detail({ stage, done, total }: NonNullable<CrawlStatus["progress"]>): string {
  const unit = stage === "reading" ? "pages found so far" : "passages";
  return `${done.toLocaleString("en")} of ${total.toLocaleString("en")} ${unit}`;
}
