import type { CompetitorList } from "@/lib/api";

import styles from "./competitors.module.css";
import { AddCompetitor, RejectSuggestion, RemoveCompetitor } from "./forms";

const same = (a: string, b: string) => a.trim().toLowerCase() === b.trim().toLowerCase();

/** The tracked competitors, the box to add one, and the businesses AI named (FR-3.1). Used on
 * Competitors and in setup. The server counts against the plan. */
export function CompetitorPicker({
  brand,
  competitors,
  planName,
  known = [],
}: {
  brand: string;
  competitors: CompetitorList;
  planName: string;
  /** Names the owner typed in setup: offered here, never tracked by themselves. */
  known?: string[];
}) {
  const { limit } = competitors;
  const used = competitors.competitors.length;
  const room = limit === null || used < limit;
  const untracked = known.filter(
    (name) =>
      !competitors.competitors.some((c) => same(c.name ?? c.domain, name)) &&
      !competitors.suggestions.some((s) => same(s.name, name)),
  );
  return (
    <>
      {used === 0 ? (
        <p className="muted">No competitors yet. Add one, or accept a business AI named.</p>
      ) : (
        <ul className={styles.chips}>
          {competitors.competitors.map((c) => (
            <li key={c.id} className="tag">
              <strong title={c.domain}>{c.name ?? c.domain}</strong>
              <span>
                ·{" "}
                {c.crawl?.status === "failed"
                  ? "Site not read"
                  : c.crawl?.status === "succeeded" || c.crawl?.status === "partial"
                    ? `${c.crawl.pages_read} pages read`
                    : "Reading site…"}
              </span>
              <RemoveCompetitor brand={brand} id={c.id} name={c.name ?? c.domain} />
            </li>
          ))}
        </ul>
      )}
      {limit !== 0 && <AddCompetitor brand={brand} full={!room} />}
      <p className="muted">
        {limit === null ? `${used} tracked` : `${Math.min(used, limit)} of ${limit} on ${planName}`}
        . Directories and media are not competitors: they appear in Off-Site.
      </p>
      {untracked.length > 0 && (
        <>
          <h3>You told us about</h3>
          <ul className={styles.suggestions}>
            {untracked.map((name) => (
              <li key={name}>
                <strong>{name}</strong>
                {room ? (
                  <AddCompetitor brand={brand} name={name} />
                ) : (
                  <span className="muted">Plan limit reached</span>
                )}
              </li>
            ))}
          </ul>
        </>
      )}
      {competitors.suggestions.length > 0 && (
        <>
          <h3>Suggested from AI answers</h3>
          <p className="muted">
            Businesses named in your last {competitors.answers} answers. Accept the ones that really
            compete with you.
          </p>
          <ul className={styles.suggestions}>
            {competitors.suggestions.map((s) => (
              <li key={s.name}>
                <span>
                  <strong>{s.name}</strong>{" "}
                  <span className="muted">
                    named in {s.answers} of {competitors.answers} answers
                  </span>
                </span>
                {room ? (
                  <AddCompetitor brand={brand} name={s.name} />
                ) : (
                  <span className="muted">Plan limit reached</span>
                )}
                <RejectSuggestion brand={brand} name={s.name} />
              </li>
            ))}
          </ul>
        </>
      )}
    </>
  );
}
