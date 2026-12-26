import type { ReactNode } from "react";

import { Heading, Info } from "@/components/info";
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
  part: "cards" | "channels" | "details";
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
  if (lock && part !== "cards") return null;
  if (lock)
    return (
      <LockedCard title="Your Google data" lock={lock}>
        AI visits and sessions from Google Analytics, and Google clicks and impressions from Search
        Console, read-only from your own accounts.
      </LockedCard>
    );
  if (status === "error" || summary === "error" || summary === null)
    return part !== "cards" ? null : (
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
            info="Detected AI referrals are undercounted: some AI visits arrive with no referrer and appear as Direct."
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
      </>
    );
  if (part === "channels")
    return (
      <BarsCard
        id="channels"
        title="Acquisition by channel"
        rows={ga4?.channels}
        period={ga4}
        connect={ga4Missing}
        empty="No sessions in this period."
      />
    );
  return (
    <>
      <GraphCard
        id="ai-traffic"
        title="AI traffic over time"
        caption="Detected AI referral visits per day (GA4)"
        days={ga4?.daily_ai_sessions}
        period={ga4}
        connect={ga4Missing}
        unit="AI visits"
        tone="ai"
      />
      <GraphCard
        id="google-clicks"
        title="Organic Google Search Traffic"
        caption="Clicks per day (Search Console)"
        days={gsc?.daily_clicks}
        period={gsc}
        connect={gscMissing}
        unit="Google clicks"
        tone="google"
      />
      <div className={styles.columns}>
        <Countries summary={gsc} connect={gscMissing} />
        <BarsCard
          id="ai-sources"
          title="AI traffic by source"
          rows={ga4?.ai_sources}
          period={ga4}
          connect={ga4Missing}
          empty="No visits from AI assistants were detected in this period."
        />
      </div>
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

/** The number of days a period covers, both ends included. */
const span = (period: NonNullable<Period>) =>
  Math.round((Date.parse(period.as_of) - Date.parse(period.start)) / 86_400_000) + 1;

function Source({ name, period }: { name?: string; period: NonNullable<Period> }) {
  return (
    <span className="muted" title={`Your accounts: ${date(period.start)} to ${date(period.as_of)}`}>
      {name && `${name}, `}
      {span(period)} days to {date(period.as_of)}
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
  info?: string;
  period: Period;
  connect: string;
}) {
  const { title, source, value, detail, info, period, connect } = props;
  return (
    <section className="card kpi" aria-label={title}>
      <div className="titled">
        <span className="muted">
          {title} ({source})
        </span>
        {info && <Info label={title}>{info}</Info>}
      </div>
      {value != null && period ? (
        <>
          <strong>{value}</strong>
          {detail && <span className="muted">{detail}</span>}
          <Source period={period} />
        </>
      ) : (
        <Missing connect={connect} />
      )}
    </section>
  );
}

function Frame(props: { id: string; title: string; caption?: string; children: ReactNode }) {
  return (
    <section className="card" aria-labelledby={props.id}>
      {props.caption ? (
        <Heading id={props.id} title={props.title}>
          {props.caption}
        </Heading>
      ) : (
        <h2 id={props.id}>{props.title}</h2>
      )}
      {props.children}
    </section>
  );
}

/** One series as a daily line, with a native tooltip on each and the same data as a table. */
function GraphCard(props: {
  id: string;
  title: string;
  caption: string;
  days: Day[] | undefined;
  period: Period;
  connect: string;
  unit: string;
  tone: "ai" | "google";
}) {
  const { days, period, unit } = props;
  return (
    <Frame id={props.id} title={props.title} caption={props.caption}>
      {days && period ? (
        <>
          {props.tone === "ai" && days.length < 42 && (
            <p className="note">
              No forecast shown yet: it needs about 6 weekly points and you have{" "}
              {Math.floor(days.length / 7)}.
            </p>
          )}
          <Line
            days={days}
            label={`${props.title}: ${unit} per day`}
            unit={unit}
            tone={props.tone}
          />
          <div className="hidden-text">
            <table>
              <caption>{props.title}</caption>
              <tbody>
                {days.map((d) => (
                  <tr key={d.date}>
                    <th scope="row">{date(d.date)}</th>
                    <td>{number(d.value)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      ) : (
        <Missing connect={props.connect} />
      )}
    </Frame>
  );
}

/** Round steps for the axis: 1, 2 or 5 times a power of ten, five at most. */
export function axisSteps(top: number): number[] {
  const raw = Math.max(1, top / 5);
  const power = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 5, 10].map((m) => m * power).find((s) => s >= raw) ?? raw;
  return Array.from({ length: Math.ceil(top / step) + 1 }, (_, i) => i * step);
}

function Line({
  days,
  label,
  unit,
  tone,
}: {
  days: Day[];
  label: string;
  unit: string;
  tone: "ai" | "google";
}) {
  const highest = Math.max(0, ...days.map((d) => d.value));
  const steps = axisSteps(Math.max(1, highest));
  const top = steps.at(-1) ?? 1;
  const [width, height, left, bottom] = [960, 250, 52, 28];
  const x = (i: number) => left + (i * (width - left - 14)) / Math.max(1, days.length - 1);
  const y = (value: number) => 10 + (1 - value / top) * (height - bottom - 10);
  const every = Math.max(1, Math.ceil(days.length / 7));
  return (
    <div className={`scroll ${styles[tone]}`} role="group" aria-label={label} tabIndex={0}>
      <svg
        className={styles.line}
        viewBox={`0 0 ${width} ${height}`}
        role="img"
        aria-label={`${label}. Highest: ${number(highest)}.`}
      >
        {steps.map((s) => (
          <g key={s}>
            <line x1={left} x2={width - 14} y1={y(s)} y2={y(s)} className={styles.axis} />
            <text x={left - 8} y={y(s) + 4} textAnchor="end" className={styles.tick}>
              {number(s)}
            </text>
          </g>
        ))}
        <polyline points={days.map((d, i) => `${x(i)},${y(d.value)}`).join(" ")} />
        {days.map((d, i) => (
          <g key={d.date}>
            {i % every === 0 && (
              <text x={x(i)} y={height - 6} textAnchor="middle" className={styles.tick}>
                {date(d.date).replace(/ \d{4}$/, "")}
              </text>
            )}
            <circle cx={x(i)} cy={y(d.value)} r="3.5" />
            <circle cx={x(i)} cy={y(d.value)} r="12" className={styles.hit}>
              <title>{`${date(d.date)}: ${number(d.value)} ${unit}`}</title>
            </circle>
          </g>
        ))}
      </svg>
      <p className={styles.legend} aria-hidden="true">
        <i /> {unit}
      </p>
    </div>
  );
}

function BarsCard(props: {
  id: string;
  title: string;
  caption?: string;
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
    <Frame id="countries" title="Clicks by country">
      {summary ? (
        <>
          {summary.countries.length === 0 ? (
            <p className="muted">No clicks in this period.</p>
          ) : (
            <table>
              <thead className="hidden-text">
                <tr>
                  <th scope="col">#</th>
                  <th scope="col">Country</th>
                  <th scope="col">Clicks</th>
                </tr>
              </thead>
              <tbody>
                {summary.countries.map((c, i) => (
                  <tr key={c.code}>
                    <td>{i + 1}</td>
                    <td>{countryName(c.code)}</td>
                    <td>
                      <strong>{number(c.clicks)}</strong>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </>
      ) : (
        <Missing connect={connect} />
      )}
    </Frame>
  );
}
