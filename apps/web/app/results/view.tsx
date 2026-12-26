import Link from "next/link";
import type { ChangeResults, GoogleSummary, TrackedChange } from "@/lib/api";
import {
  counted,
  points,
  reasonText,
  shownBand,
  VERDICT_LABELS,
  VERDICT_TONES,
  type Verdict,
} from "@/lib/results";

import { Icon } from "@/components/icon";
import { Heading } from "@/components/info";
import styles from "./results.module.css";

const day = (iso: string | null | undefined) =>
  iso
    ? new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" })
    : null;

/** S-16 Results (FR-8.8, BR-27, BR-36). Every number comes from the API; nothing is projected. */
export function ResultsView({
  results,
  google = null,
}: {
  results: ChangeResults | "error";
  google?: GoogleSummary | null;
}) {
  const visits =
    google?.ga4?.channels.find((c) => /^AI/.test(c.name))?.value ?? google?.ga4?.ai_sessions;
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
      <div className="cols-4">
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
          <Link className="button" href="/improve">
            Open Improve Pages
          </Link>
        </section>
      ) : (
        <>
          <Table changes={changes} />
          <Bands changes={changes} />
        </>
      )}
      <div className="cols-2">
        <section className="card" aria-labelledby="niche">
          <Heading id="niche" title="Advice ranked for your niche">
            Only measured results are used. Nothing is ranked from guesses.
          </Heading>
          <p className="note info">
            <Icon name="lock" size={15} /> Locked: appears when at least 5 similar businesses have
            tested edits. Today: 1 (you).
          </p>
        </section>
        <section className="card" aria-labelledby="outcome">
          <Heading id="outcome" title="Outcome check with GA4">
            Comparing AI-referral visits with your measured score needs about 6 weekly points, so
            nothing is shown here yet. It will be shown as correlation, never as proof of revenue.
          </Heading>
          <p className="muted">
            {visits !== undefined && `${visits} AI-referral visits in 30 days. `}
            Starts after about 6 weekly points.
          </p>
        </section>
      </div>
    </div>
  );
}

function Header({ asOf }: { asOf: string | null }) {
  return (
    <div>
      <h1>Results</h1>
      <p className="muted">
        Did each change work? Pages you changed compared with similar pages you left alone · 95%
        bands{asOf ? "" : " · not measured yet"}
      </p>
    </div>
  );
}

function Card({ label, value, tone }: { label: string; value: number; tone?: string }) {
  return (
    <section className="card" aria-label={`${label}: ${value}`}>
      <span className="muted">{label}</span>
      <div className={`big ${tone ?? ""}`}>{value}</div>
    </section>
  );
}

function Method({ weeks }: { weeks: number }) {
  return (
    <section className="card" aria-labelledby="how">
      <Heading id="how" title="How a verdict is decided">
        When many changes are tested at once, Kyro corrects for it so one lucky result is not called
        a win. “Unclear” is a normal result. A verdict is what was observed after you published, not
        proof of cause.
      </Heading>
      <ol className={`cols-3 ${styles.steps}`}>
        <li>
          <b>1. Held-out pages</b> A few similar pages stay unchanged and are measured the same way.
        </li>
        <li>
          <b>2. Enough time</b> At least 3 weekly snapshots before any verdict. Kyro keeps updating
          it for {weeks} weeks.
        </li>
        <li>
          <b>3. Net change with a band</b> Your change minus the unchanged pages’ change. “Helped”
          only if the whole band is above zero.
        </li>
      </ol>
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
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Change</th>
              <th scope="col">Applied</th>
              <th scope="col">Changed pages</th>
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
      <p className="muted">Each cell counts first weekly answers that name you, before → after.</p>
    </section>
  );
}

/** "3 of 30 → 14 of 30"; only the first part while no week after the change is counted. */
const beforeAfter = (g: NonNullable<TrackedChange["changed"]>) =>
  counted(g.before_named, g.before_total) +
  (g.after_total ? ` → ${counted(g.after_named, g.after_total)}` : "");

function Row({ change: c }: { change: TrackedChange }) {
  const heldOut = c.evidence === "held_out";
  const why = reasonText(c.reason, c.snapshots);
  return (
    <tr>
      <td>
        <b>{c.title || c.url}</b>
        <div className="muted" title={c.held_out_pages.join(", ") || undefined}>
          {!heldOut
            ? "Before and after only: weaker evidence"
            : "Compared with similar unchanged pages"}
        </div>
      </td>
      <td>
        {day(c.detected_live_at) ?? "Not seen on your page yet"}
        <div className="muted">
          {c.weeks_since_live === null || c.weeks_since_live === undefined
            ? `Exported ${day(c.exported_at)}`
            : c.weeks_since_live === 0
              ? "first snapshot pending"
              : `${c.weeks_since_live} ${c.weeks_since_live === 1 ? "week" : "weeks"}`}
        </div>
      </td>
      <td>{c.changed ? beforeAfter(c.changed) : "—"}</td>
      <td>{c.held ? beforeAfter(c.held) : heldOut ? "—" : "None"}</td>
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
      <Heading id="bands" title="Net change and its band">
        Percentage points against unchanged pages, from −{scale} to +{scale}. A band that crosses
        the dashed zero line means the result could be noise.
      </Heading>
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
                viewBox={`0 0 ${WIDTH} 34`}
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
              </svg>
            </li>
          );
        })}
      </ul>
      <div className={`muted ${styles.ticks}`} aria-hidden="true">
        <span>−{scale}</span>
        <span>0</span>
        <span>+{scale}</span>
      </div>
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
