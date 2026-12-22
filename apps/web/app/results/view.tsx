import type { ChangeResults, TrackedChange } from "@/lib/api";
import {
  counted,
  points,
  reasonText,
  shownBand,
  VERDICT_LABELS,
  VERDICT_TONES,
  type Verdict,
} from "@/lib/results";

import styles from "./results.module.css";

const day = (iso: string | null | undefined) =>
  iso
    ? new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" })
    : null;

/** S-16 Results (FR-8.8, BR-27, BR-36). Every number comes from the API; nothing is projected. */
export function ResultsView({ results }: { results: ChangeResults | "error" }) {
  if (results === "error")
    return (
      <div className={styles.page}>
        <Header asOf={null} />
        <p className="note error">We could not load your results. Reload the page.</p>
      </div>
    );
  const { changes } = results;
  const weeks = changes.map((c) => c.week).filter((w): w is string => Boolean(w));
  const asOf = weeks.length ? weeks.sort().at(-1) : null;
  const count = (v: Verdict) => results.counts[v] ?? 0;
  return (
    <div className={styles.page}>
      <Header asOf={asOf ?? null} />
      <div className={styles.cards}>
        <Card label="Changes tracked" value={changes.length} />
        <Card label="Helped" value={count("helped")} tone="success" />
        <Card label="Unclear" value={count("unclear")} />
        <Card label="Too early" value={count("too_early") + count("not_live")} tone="warning" />
      </div>
      <Method weeks={results.test_weeks} />
      {changes.length === 0 ? (
        <section className="card" aria-labelledby="none">
          <h2 id="none">No changes to measure yet</h2>
          <p className="muted">
            When you copy, download or send a fix from Improve Pages, it appears here. Kyro checks
            your page after every crawl, and the verdict starts three weeks after the change is
            live.
          </p>
          <a className="button" href="/improve">
            Open Improve Pages
          </a>
        </section>
      ) : (
        <>
          <Table changes={changes} />
          <Bands changes={changes} />
        </>
      )}
      <section className="card" aria-labelledby="later">
        <h2 id="later">Outcome check and advice for your niche</h2>
        <p className="muted">
          Comparing AI-referral visits from Google Analytics with your measured score needs about 6
          weekly points, and advice ranked for your niche needs at least 5 similar businesses with
          tested edits. Neither exists yet, so nothing is shown here.
        </p>
      </section>
    </div>
  );
}

function Header({ asOf }: { asOf: string | null }) {
  return (
    <div>
      <h1>Results</h1>
      <p className="muted">
        Did each change work? Pages you changed compared with similar pages you left alone · 95%
        bands · {asOf ? `weeks counted up to the week of ${day(asOf)}` : "not measured yet"}
      </p>
    </div>
  );
}

function Card({ label, value, tone }: { label: string; value: number; tone?: string }) {
  return (
    <section className="card" aria-label={`${label}: ${value}`}>
      <span className="muted">{label}</span>
      <div className={`${styles.big} ${tone ? styles[tone] : ""}`}>{value}</div>
    </section>
  );
}

function Method({ weeks }: { weeks: number }) {
  return (
    <section className="card" aria-labelledby="how">
      <h2 id="how">How a verdict is decided</h2>
      <ol className={styles.steps}>
        <li>
          <b>Held-out pages.</b> When you make a change, Kyro sets aside up to 3 similar pages you
          left unchanged. Their questions are measured the same way, in the same weeks, on the same
          engines.
        </li>
        <li>
          <b>Enough time.</b> At least 3 weekly snapshots after the change is live before any
          verdict. Kyro keeps updating it for {weeks} weeks.
        </li>
        <li>
          <b>Net change with a band.</b> Your page&rsquo;s change in mentions minus the unchanged
          pages&rsquo; change. Each question counts once, so one question that moved on its own
          widens the band. &ldquo;Helped&rdquo; only if the whole band is above zero and your own
          page&rsquo;s rate rose.
        </li>
      </ol>
      <p className="muted">
        When several changes are tested at once, each band is widened so one lucky result is not
        called a win. &ldquo;Unclear&rdquo; is a normal result: most small changes need more weeks
        or more questions. A verdict is what was observed after you published, compared with pages
        you left unchanged. It is not proof of cause, and Kyro cannot promise rankings, mentions or
        customers.
      </p>
    </section>
  );
}

function Tag({ change }: { change: TrackedChange }) {
  const verdict = change.verdict as Verdict;
  return <span className={`tag ${VERDICT_TONES[verdict]}`}>{VERDICT_LABELS[verdict]}</span>;
}

function Table({ changes }: { changes: TrackedChange[] }) {
  return (
    <section className="card" aria-labelledby="mentions">
      <h2 id="mentions">Mentions in tracked answers</h2>
      <div className={styles.scroll}>
        <table>
          <thead>
            <tr>
              <th scope="col">Change</th>
              <th scope="col">Applied</th>
              <th scope="col">Your page</th>
              <th scope="col">Unchanged pages</th>
              <th scope="col">Net change</th>
              <th scope="col">Verdict</th>
            </tr>
          </thead>
          <tbody>
            {changes.map((c) => (
              <Row key={c.change_set_id} change={c} />
            ))}
          </tbody>
        </table>
      </div>
      <p className="muted">
        Each cell counts first weekly answers that name you, before → after, over every engine of
        your plan. Re-runs and spot-checks are not counted.
      </p>
    </section>
  );
}

function Row({ change: c }: { change: TrackedChange }) {
  const heldOut = c.evidence === "held_out";
  const why = reasonText(c.reason, c.snapshots);
  return (
    <tr>
      <td>
        <b>{c.title || c.url}</b>
        <div className="muted">
          {!heldOut
            ? "Before and after only: weaker evidence"
            : c.held_out_pages.length
              ? `Compared with ${c.held_out_pages.join(", ")}`
              : "Compared with similar pages you left unchanged"}
        </div>
      </td>
      <td>
        {day(c.detected_live_at) ?? "Not seen on your page yet"}
        <div className="muted">
          {c.weeks_since_live === null || c.weeks_since_live === undefined
            ? `Exported ${day(c.exported_at)}`
            : `${c.weeks_since_live} weeks ago`}
        </div>
      </td>
      <td>
        {c.changed
          ? `${counted(c.changed.before_named, c.changed.before_total)} → ${counted(c.changed.after_named, c.changed.after_total)}`
          : "—"}
      </td>
      <td>
        {c.held
          ? `${counted(c.held.before_named, c.held.before_total)} → ${counted(c.held.after_named, c.held.after_total)}`
          : heldOut
            ? "—"
            : "None"}
      </td>
      <td>
        {c.net !== null && c.net !== undefined && c.low != null && c.high != null ? (
          <>
            <b>{points(c.net)} pts</b>
            <div className="muted">
              {Math.round((c.level ?? 0.95) * 1000) / 10}% band{" "}
              {shownBand(c.low, c.high, heldOut).map(points).join(" to ")}
            </div>
          </>
        ) : (
          "—"
        )}
      </td>
      <td>
        <Tag change={c} />
        {why && <div className="muted">{why}</div>}
        {c.model_changed && (
          <div className="muted">An engine changed its model during this test.</div>
        )}
      </td>
    </tr>
  );
}

const WIDTH = 360;
const PAD = 12;

/** The axis reaches the widest band shown: ±100 points, up to ±200 for a held-out difference. */
export function scaleOf(changes: TrackedChange[]): number {
  const widest = changes.reduce((most, c) => {
    if (c.low == null || c.high == null) return most;
    const [low, high] = shownBand(c.low, c.high, c.evidence === "held_out");
    return Math.max(most, Math.abs(low) * 100, Math.abs(high) * 100);
  }, 0);
  return Math.min(200, Math.max(100, Math.ceil(widest / 50) * 50));
}

function Bands({ changes }: { changes: TrackedChange[] }) {
  const scale = scaleOf(changes);
  const x = (pts: number) =>
    (
      PAD +
      ((Math.max(-scale, Math.min(scale, pts)) + scale) / (2 * scale)) * (WIDTH - 2 * PAD)
    ).toFixed(1);
  return (
    <section className="card" aria-labelledby="bands">
      <h2 id="bands">Net change and its band</h2>
      <p className="muted">
        Percentage points against unchanged pages, from −{scale} to +{scale}. A band that crosses
        the dashed zero line means the result could be noise.
      </p>
      <ul className={styles.bands}>
        {changes.map((c) => {
          const name = c.title || c.url;
          if (c.net == null || c.low == null || c.high == null)
            return (
              <li key={c.change_set_id}>
                <b>{name}</b>
                <span className="muted">Waiting for enough weekly snapshots</span>
              </li>
            );
          const [low, high] = shownBand(c.low, c.high, c.evidence === "held_out");
          const tone = c.verdict === "helped" ? "var(--color-success)" : "var(--color-muted)";
          return (
            <li key={c.change_set_id}>
              <b>{name}</b>
              <svg
                viewBox={`0 0 ${WIDTH} 48`}
                width="100%"
                role="img"
                aria-label={`${name}: net change ${points(c.net)} points, band ${points(low)} to ${points(high)}, ${VERDICT_LABELS[c.verdict as Verdict]}`}
              >
                <line
                  x1={x(0)}
                  x2={x(0)}
                  y1="2"
                  y2="32"
                  stroke="var(--color-muted)"
                  strokeDasharray="3 3"
                />
                <line
                  x1={x(low * 100)}
                  x2={x(high * 100)}
                  y1="17"
                  y2="17"
                  strokeWidth="4"
                  strokeLinecap="round"
                  stroke={tone}
                />
                <circle cx={x(c.net * 100)} cy="17" r="6" fill={tone} />
                {[-scale, 0, scale].map((tick) => (
                  <text
                    key={tick}
                    x={x(tick)}
                    y="45"
                    fontSize="11"
                    textAnchor={tick < 0 ? "start" : tick > 0 ? "end" : "middle"}
                    fill="var(--color-muted)"
                    aria-hidden="true"
                  >
                    {tick > 0 ? `+${tick}` : tick < 0 ? `−${-tick}` : "0"}
                  </text>
                ))}
              </svg>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

/** The dashboard card "Did the changes work?" (FR-8.1): the latest verdicts, newest first. */
export function ChangesSummary({ results }: { results: ChangeResults | "error" | null }) {
  if (results === null) return null;
  return (
    <section className="card" aria-labelledby="did-it-work">
      <div className="row">
        <h2 id="did-it-work">Did the changes work?</h2>
        <a className="push" href="/results">
          Open Results
        </a>
      </div>
      {results === "error" ? (
        <p className="note error">We could not load your results. Reload the page.</p>
      ) : results.changes.length === 0 ? (
        <p className="muted">
          No change is being measured yet. Fixes you export from Improve Pages appear here.
        </p>
      ) : (
        <ul className={styles.summary}>
          {results.changes.slice(0, 5).map((c) => (
            <li key={c.change_set_id}>
              <span>{c.title || c.url}</span>
              <Tag change={c} />
            </li>
          ))}
        </ul>
      )}
      <p className="muted">
        Compared with similar pages left unchanged. &ldquo;Unclear&rdquo; is a normal result.
      </p>
    </section>
  );
}
