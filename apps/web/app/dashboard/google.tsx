import type { ReactNode } from "react";

import { LockedCard } from "@/components/locks";
import type { GoogleStatus, GoogleSummary } from "@/lib/api";
import type { Lock } from "@/lib/locks";
import { date } from "@/lib/words";

import styles from "./dashboard.module.css";

type Props = {
  status: GoogleStatus | "error";
  summary: GoogleSummary | "error" | null; // Null when the plan does not include Google data.
  lock: Lock | null;
  /** FR-8.1 order: the four cards near the top, the graphs and tables further down. */
  part: "cards" | "details";
};
type Day = { date: string; value: number };
type Named = { name: string; value: number };

const CONNECT = "/settings?tab=connections";
const number = (value: number) => value.toLocaleString("en-GB");
const countries = new Intl.DisplayNames(["en"], { type: "region" });
const countryName = (code: string) => {
  try {
    return code.length === 2 ? (countries.of(code) ?? code) : code;
  } catch {
    return code;
  }
};

/**
 * FR-8.1: the four Google cards, two graphs, channels, AI sources and countries. Every number comes
 * from the owner's own GA4 or Search Console import, tagged "Your accounts" with its period. A
 * product without data shows a connect prompt, never a number (BR-42, FT-73).
 */
export function GoogleSection({ status, summary, lock, part }: Props) {
  if (lock && part === "details") return null;
  if (lock)
    return (
      <LockedCard title="Your Google data" lock={lock}>
        AI visits and sessions from Google Analytics, and Google clicks and impressions from Search
        Console, read-only from your own accounts.
      </LockedCard>
    );
  if (status === "error" || summary === "error" || summary === null)
    return part === "details" ? null : (
      <p className="note error" role="alert">
        Your Google data could not be loaded. Try again in a moment.
      </p>
    );
  const state = (provider: "ga4" | "gsc") =>
    status.connections.find((c) => c.provider === provider)?.status ?? null;
  const ga4 = summary.ga4;
  const gsc = summary.gsc;
  // What to show instead of a number: the next step, or that the first import is on its way.
  const missing = (provider: "ga4" | "gsc", connect: string) =>
    (
      ({
        active: "Not imported yet",
        choose_property: "Choose a property",
        reconnect: "Reconnect",
      }) as Record<string, string>
    )[state(provider) ?? ""] ?? connect;
  const ga4Missing = missing("ga4", "Connect Analytics");
  const gscMissing = missing("gsc", "Connect Search Console");
  const none = status.connections.length === 0 && !ga4 && !gsc;
  if (part === "cards")
    return (
      <>
        {none && <Banner available={status.available} />}
        <Reconnect show={state("ga4") === "reconnect" || state("gsc") === "reconnect"} />
        <div className={styles.kpis}>
          <Kpi
            title="AI visits"
            source="GA4"
            value={ga4 && number(ga4.ai_sessions)}
            detail={
              ga4 &&
              (ga4.sessions > 0
                ? `${((ga4.ai_sessions / ga4.sessions) * 100).toFixed(1)}% of ${number(ga4.sessions)} sessions`
                : "No sessions in this period")
            }
            period={ga4}
            connect={ga4Missing}
          />
          <Kpi
            title="Google clicks"
            source="Search Console"
            value={gsc && number(gsc.clicks)}
            period={gsc}
            connect={gscMissing}
          />
          <Kpi
            title="Impressions"
            source="Search Console"
            value={gsc && number(gsc.impressions)}
            period={gsc}
            connect={gscMissing}
          />
          <Kpi
            title="Total sessions"
            source="GA4"
            value={ga4 && number(ga4.sessions)}
            period={ga4}
            connect={ga4Missing}
          />
        </div>
        {ga4 && (
          <p className={`note info ${styles.flat}`}>
            AI visits are undercounted: many assistants send no referrer, so some of their visitors
            appear as Direct.
          </p>
        )}
      </>
    );
  return (
    <>
      <div className={styles.columns}>
        <GraphCard
          id="ai-traffic"
          title="AI traffic over time"
          caption="Visits from AI assistants per day (GA4)"
          days={ga4?.daily_ai_sessions}
          period={ga4}
          connect={ga4Missing}
          unit="AI visits"
        />
        <GraphCard
          id="google-clicks"
          title="Organic Google search traffic"
          caption="Clicks per day (Search Console)"
          days={gsc?.daily_clicks}
          period={gsc}
          connect={gscMissing}
          unit="clicks"
        />
      </div>
      <div className={styles.columns}>
        <BarsCard
          id="channels"
          title="Acquisition by channel"
          caption="GA4 sessions"
          rows={ga4?.channels}
          period={ga4}
          connect={ga4Missing}
          empty="No sessions in this period."
        />
        <BarsCard
          id="ai-sources"
          title="AI traffic by source"
          caption="Visits from AI assistants (GA4)"
          rows={ga4?.ai_sources}
          period={ga4}
          connect={ga4Missing}
          empty="No visits from AI assistants were detected in this period."
        />
      </div>
      <Countries summary={gsc} connect={gscMissing} />
    </>
  );
}

function Banner({ available }: { available: boolean }) {
  return (
    <section className={`note info ${styles.flat}`} aria-label="Connect Google">
      <strong>Optional:</strong> connect Google Analytics and Search Console to see AI visits and
      Google clicks from your own accounts, next to what AI assistants say. Read-only.{" "}
      {available ? (
        <a href={CONNECT}>Connect Google</a>
      ) : (
        <span>Google connections are not switched on yet.</span>
      )}
    </section>
  );
}

function Reconnect({ show }: { show: boolean }) {
  if (!show) return null;
  return (
    <p className={`note error ${styles.flat}`} role="status">
      Google access has ended, so these numbers are not being updated. Your history is kept.{" "}
      <a href={CONNECT}>Reconnect</a>
    </p>
  );
}

type Period = { start: string; as_of: string } | null | undefined;

function Source({ name, period }: { name: string; period: NonNullable<Period> }) {
  return (
    <span className="muted">
      {name} · Your accounts · {date(period.start)} to {date(period.as_of)}
    </span>
  );
}

function Missing({ connect }: { connect: string }) {
  if (connect === "Not imported yet")
    return <p className="muted">Not imported yet. The first import runs within the hour.</p>;
  return (
    <a className="button" href={CONNECT}>
      {connect}
    </a>
  );
}

function Kpi(props: {
  title: string;
  source: string;
  value: string | null | undefined;
  detail?: string | null;
  period: Period;
  connect: string;
}) {
  const { title, source, value, detail, period, connect } = props;
  return (
    <section className={`card ${styles.kpi}`} aria-label={title}>
      <span className="muted">
        {title} ({source})
      </span>
      {value != null && period ? (
        <>
          <strong className={styles.big}>{value}</strong>
          {detail && <span className="muted">{detail}</span>}
          <Source name={source} period={period} />
        </>
      ) : (
        <Missing connect={connect} />
      )}
    </section>
  );
}

function Frame(props: { id: string; title: string; caption: string; children: ReactNode }) {
  return (
    <section className="card" aria-labelledby={props.id}>
      <h2 id={props.id}>{props.title}</h2>
      <p className="muted">{props.caption}</p>
      {props.children}
    </section>
  );
}

/** One series of daily columns, with a native tooltip on each and the same data as a table. */
function GraphCard(props: {
  id: string;
  title: string;
  caption: string;
  days: Day[] | undefined;
  period: Period;
  connect: string;
  unit: string;
}) {
  const { days, period, unit } = props;
  return (
    <Frame id={props.id} title={props.title} caption={props.caption}>
      {days && period ? (
        <>
          <Columns days={days} label={`${props.title}: ${unit} per day`} unit={unit} />
          <Source name={props.caption.includes("GA4") ? "GA4" : "Search Console"} period={period} />
          <details>
            <summary>Show as table</summary>
            <table className={styles.table}>
              <thead>
                <tr>
                  <th scope="col">Day</th>
                  <th scope="col">{unit}</th>
                </tr>
              </thead>
              <tbody>
                {days.map((d) => (
                  <tr key={d.date}>
                    <td>{date(d.date)}</td>
                    <td>{number(d.value)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </details>
        </>
      ) : (
        <Missing connect={props.connect} />
      )}
    </Frame>
  );
}

function Columns({ days, label, unit }: { days: Day[]; label: string; unit: string }) {
  const top = Math.max(1, ...days.map((d) => d.value));
  const width = 300;
  const height = 120;
  const step = width / days.length;
  const bar = Math.max(2, step - 2); // A 2px gap of surface between columns.
  return (
    <svg
      className={styles.columnsChart}
      viewBox={`0 0 ${width} ${height + 16}`}
      role="img"
      aria-label={`${label}. Highest: ${number(top)}.`}
    >
      <line x1="0" x2={width} y1={height} y2={height} className={styles.axis} />
      <text x="0" y={height + 13} className={styles.tick}>
        {date(days[0]?.date ?? "")}
      </text>
      <text x={width} y={height + 13} textAnchor="end" className={styles.tick}>
        {date(days.at(-1)?.date ?? "")}
      </text>
      <text x="0" y="9" className={styles.tick}>
        {number(top)}
      </text>
      {days.map((d, i) => {
        const h = d.value === 0 ? 0 : Math.max(2, (d.value / top) * (height - 14));
        return (
          <g key={d.date}>
            <rect x={i * step} y={0} width={step} height={height} className={styles.hit}>
              <title>{`${date(d.date)}: ${number(d.value)} ${unit}`}</title>
            </rect>
            {h > 0 && (
              <rect
                x={i * step + 1}
                y={height - h}
                width={bar}
                height={h}
                rx="2"
                className={styles.column}
              >
                <title>{`${date(d.date)}: ${number(d.value)} ${unit}`}</title>
              </rect>
            )}
          </g>
        );
      })}
    </svg>
  );
}

function BarsCard(props: {
  id: string;
  title: string;
  caption: string;
  rows: Named[] | undefined;
  period: Period;
  connect: string;
  empty: string;
}) {
  const { rows, period } = props;
  const top = Math.max(1, ...(rows ?? []).map((r) => r.value));
  return (
    <Frame id={props.id} title={props.title} caption={props.caption}>
      {rows && period ? (
        <>
          {rows.length === 0 ? (
            <p className="muted">{props.empty}</p>
          ) : (
            <ul className={styles.bars}>
              {rows.map((r) => (
                <li key={r.name}>
                  <span>{r.name}</span>
                  <div className="bar" aria-hidden="true">
                    <span style={{ width: `${Math.max(2, Math.round((r.value / top) * 100))}%` }} />
                  </div>
                  <strong>{number(r.value)}</strong>
                </li>
              ))}
            </ul>
          )}
          <Source name="GA4" period={period} />
        </>
      ) : (
        <Missing connect={props.connect} />
      )}
    </Frame>
  );
}

function Countries({ summary, connect }: { summary: GoogleSummary["gsc"]; connect: string }) {
  return (
    <Frame id="countries" title="Clicks by country" caption="Google clicks (Search Console)">
      {summary ? (
        <>
          {summary.countries.length === 0 ? (
            <p className="muted">No clicks in this period.</p>
          ) : (
            <table className={styles.table}>
              <thead>
                <tr>
                  <th scope="col">Country</th>
                  <th scope="col">Clicks</th>
                  <th scope="col">Impressions</th>
                </tr>
              </thead>
              <tbody>
                {summary.countries.map((c) => (
                  <tr key={c.code}>
                    <td>{countryName(c.code)}</td>
                    <td>{number(c.clicks)}</td>
                    <td>{number(c.impressions)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <Source name="Search Console" period={summary} />
        </>
      ) : (
        <Missing connect={connect} />
      )}
    </Frame>
  );
}
