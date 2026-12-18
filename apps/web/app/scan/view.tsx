import type { Brand, SiteReadiness } from "@/lib/api";
import { groups, NOT_CHECKED, passed, scored, type Verdict, verdict } from "@/lib/scan";
import { dateTime } from "@/lib/words";

import { ScanAgain } from "./button";
import styles from "./scan.module.css";

const TAG: Record<Verdict, string> = {
  Pass: "tag success",
  Partly: "tag warning",
  "Needs fixing": "tag error",
  "Not scored": "tag",
};

export function ScanView({
  brand,
  scanning,
  readiness,
}: {
  brand: Brand;
  scanning: boolean;
  readiness: SiteReadiness | "error" | null;
}) {
  return (
    <main className={styles.page}>
      <div className="row">
        <div>
          <h1>Website Scan</h1>
          <p className="muted">
            Can AI assistants reach and read {brand.domain}?
            {readiness &&
              readiness !== "error" &&
              ` Last checked ${dateTime(readiness.computed_at)}.`}
          </p>
        </div>
        <div className="push">
          <ScanAgain brand={brand.id} scanning={scanning} />
        </div>
      </div>
      {readiness === "error" ? (
        <p className="note error" role="alert">
          The scan could not be loaded. Try again in a minute.
        </p>
      ) : readiness === null ? (
        <section className="card">
          <h2>Not checked yet</h2>
          <p className="muted">
            {scanning
              ? "We are reading your site. The checks appear here when it is done."
              : "No scan of your site has finished yet."}
          </p>
        </section>
      ) : (
        <Checks readiness={readiness} />
      )}
    </main>
  );
}

function Checks({ readiness }: { readiness: SiteReadiness }) {
  const { eligibility, content } = groups(readiness.checks);
  return (
    <>
      <div className={styles.cards}>
        <section className="card">
          <p className="muted">Readiness</p>
          <p className={styles.big}>{Math.round(readiness.score)}/100</p>
        </section>
        <section className="card">
          <p className="muted">Eligibility checks passed</p>
          <p className={styles.big}>
            {passed(eligibility)}/{scored(eligibility)}
          </p>
        </section>
        <section className="card">
          <p className="muted">Content checks passed</p>
          <p className={styles.big}>
            {passed(content)}/{scored(content)}
          </p>
        </section>
        <section className="card">
          <p className="muted">Pages the crawler could read</p>
          <p className={styles.big}>{readiness.pages_read}</p>
        </section>
      </div>
      <Group
        title="Eligibility"
        why="An assistant cannot cite a page it cannot reach or read, whatever the page says, so these come first."
        checks={eligibility}
        footer={`Not checked yet: ${NOT_CHECKED.join(", ")}.`}
      />
      <Group
        title="Content"
        why="What a reachable page says: whether it answers your customers' questions plainly."
        checks={content}
      />
      <p className="muted">
        This counts the pages Kyro could read, not pages any assistant has indexed: no engine
        publishes that. llms.txt is shown for information only. Pass means at least 80% of a
        check&apos;s points.
      </p>
    </>
  );
}

function Group({
  title,
  why,
  checks,
  footer,
}: {
  title: string;
  why: string;
  checks: SiteReadiness["checks"];
  footer?: string;
}) {
  return (
    <section className="card" aria-labelledby={`group-${title}`}>
      <h2 id={`group-${title}`}>{title}</h2>
      <p className="muted">{why}</p>
      <ul className={styles.list}>
        {checks.map((check) => {
          const result = verdict(check);
          return (
            <li key={check.id} className={styles.item}>
              <strong>{check.label}</strong>
              <span>
                <span className={TAG[result]}>{result}</span>
                {check.max_points > 0 && (
                  <span className="muted">
                    {" "}
                    {Math.round(check.points * 10) / 10} of {check.max_points} points
                  </span>
                )}
              </span>
              <span className="muted">{check.detail}</span>
            </li>
          );
        })}
      </ul>
      {footer && <p className="muted">{footer}</p>}
    </section>
  );
}
