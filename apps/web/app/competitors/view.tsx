import Link from "next/link";
import type { ReactNode } from "react";

import { SectionHead } from "@/components/section-head";
import { StatusTag } from "@/components/tags";
import type { Brand, CompetitorList, ShareOfVoice, TopicGaps, WhereTheyWin } from "@/lib/api";
import {
  changeText,
  ENGINE_NAMES,
  LINE_COLOURS,
  percent,
  scaleTop,
  weekLabel,
} from "@/lib/competitors";
import type { Lock } from "@/lib/locks";
import { place } from "@/lib/words";

import styles from "./competitors.module.css";
import { CollapseAll, MarkDone, OptimizeButton, RefreshButton, TrendToggle } from "./forms";
import { type KeywordTable, KeywordSection } from "./keywords";
import { NewPagesSection, type NewPagesData } from "./new-pages";
import { CompetitorPicker } from "./picker";
import { Icon } from "@/components/icon";
import { Info } from "@/components/info";

/** `named`: how many answers name the competitor, when the API counts it itself. */
type Tracked = CompetitorList["competitors"][number] & { named?: { k: number; n: number } };
type Loaded<T> = T | "error";
type Props = {
  brand: Brand;
  planName: string;
  competitors: Loaded<CompetitorList>;
  sov: Loaded<ShareOfVoice>;
  wins: Loaded<WhereTheyWin>;
  gaps: Loaded<TopicGaps> | Lock;
  newPages: NewPagesData;
  keywords: {
    opportunity: KeywordTable;
    improvement: KeywordTable;
    filters: { o_top: number | null; o_q: string; i_top: number | null; i_q: string };
  };
  engine: string;
  showCompleted: boolean;
  keys: { competitors: string; voice: string; gaps: string };
};

const failed = <p className="note error">We could not load this section. Reload the page.</p>;
const dateTime = (iso: string | null) =>
  iso
    ? new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" })
    : null;

/** S-7 Competitors (FR-3.1 to FR-3.9). Every number comes from the API. */
export function CompetitorsView(props: Props) {
  const { brand, sov } = props;
  const asOf = sov !== "error" ? dateTime(sov.data_as_of) : null;
  const analyzed =
    props.competitors === "error"
      ? []
      : props.competitors.competitors.map((c) => c.name ?? c.domain);
  return (
    <div className={styles.page}>
      <div className="row">
        <div>
          <h1>Competitors</h1>
          <p className="muted">Discover what your competitors win that you don’t</p>
        </div>
        <div className="push">
          <CollapseAll />
        </div>
      </div>
      <p className="note info">
        Analyzing competitors for {brand.domain}
        {place(brand.city, brand.country) && ` · ${place(brand.city, brand.country)}`} · English ·{" "}
        {asOf ? `data as of ${asOf}` : "not measured yet"}
      </p>
      <YourCompetitors {...props} />
      <VoiceSection {...props} />
      <GapsSection {...props} />
      <NewPagesSection brand={props.brand.id} data={props.newPages} />
      <KeywordSection
        brand={brand.id}
        kind="opportunity"
        table={props.keywords.opportunity}
        analyzed={analyzed}
        top={props.keywords.filters.o_top}
        q={props.keywords.filters.o_q}
      />
      <KeywordSection
        brand={brand.id}
        kind="improvement"
        table={props.keywords.improvement}
        analyzed={analyzed}
        top={props.keywords.filters.i_top}
        q={props.keywords.filters.i_q}
      />
    </div>
  );
}

function Section(props: {
  id: string;
  title: string;
  badge: ReactNode;
  sub: string;
  refresh?: ReactNode;
  children: ReactNode;
}) {
  return (
    <details className="card" open data-section id={props.id}>
      <SectionHead title={props.title} badge={props.badge} sub={props.sub} />
      {props.refresh && <div className={styles.refresh}>{props.refresh}</div>}
      <div className={styles.body}>{props.children}</div>
    </details>
  );
}

function YourCompetitors({ brand, competitors, planName, keys, sov, engine }: Props) {
  if (competitors === "error")
    return (
      <Section id="yours" title="Your competitors" badge="–" sub="Brands that compete with you">
        {failed}
      </Section>
    );
  const used = competitors.competitors.length;
  return (
    <Section
      id="yours"
      title="Your competitors"
      badge={used}
      sub="Brands that compete with you"
      refresh={
        used > 0 && (
          <RefreshButton brand={brand.id} section="competitors" idempotencyKey={keys.competitors} />
        )
      }
    >
      <CompetitorPicker
        brand={brand.id}
        competitors={competitors}
        planName={planName}
        named={Object.fromEntries([
          ...(sov === "error" || engine !== "all"
            ? []
            : sov.businesses.flatMap((b) =>
                b.competitor_id && b.current ? [[b.competitor_id, b.current] as const] : [],
              )),
          ...competitors.competitors.flatMap((c: Tracked) =>
            c.named ? [[c.id, c.named] as const] : [],
          ),
        ])}
      />
    </Section>
  );
}

function VoiceSection({ brand, sov, wins, engine, keys }: Props) {
  const head = {
    id: "voice",
    title: "AI visibility and Share of Voice",
    sub: "Who AI names across your tracked questions",
  };
  if (sov === "error")
    return (
      <Section {...head} badge="–">
        {failed}
      </Section>
    );
  const businesses = sov.businesses;
  const you = businesses.find((b) => b.is_own);
  const latest = sov.weeks.at(-1);
  return (
    <Section
      {...head}
      badge={businesses.length}
      refresh={
        <RefreshButton brand={brand.id} section="share_of_voice" idempotencyKey={keys.voice} />
      }
    >
      <nav className={styles.engines} aria-label="Engine">
        {sov.engines.map((e) => (
          <a
            key={e}
            className="button pill"
            href={e === "all" ? "/competitors" : `/competitors?engine=${e}`}
            aria-current={e === engine ? "page" : undefined}
          >
            {ENGINE_NAMES[e] ?? e}
          </a>
        ))}
      </nav>
      {!you?.current || !latest ? (
        <p className="muted">
          Not measured yet. Share of Voice appears after the first full week of answers
          {engine !== "all" ? ` from ${ENGINE_NAMES[engine]}` : ""}.
        </p>
      ) : (
        <>
          <dl className={styles.headline}>
            <div>
              <dt>Your share of AI answers</dt>
              <dd>
                <strong className="big">{percent(you.current.share)}%</strong>{" "}
                <Change points={you.change_points} change={you.change} weeks={sov.weeks.length} />
              </dd>
            </div>
            <div>
              <dt>Rank</dt>
              <dd>
                <strong className={styles.rank}>#{you.rank}</strong> of{" "}
                {businesses.filter((b) => b.rank).length} brands
                {you.rank_within_noise && <span className="muted"> · within noise</span>}
              </dd>
            </div>
            {sov.leader && (
              <div>
                <dt>Leader</dt>
                <dd>
                  <strong className={styles.leader}>
                    {sov.leader.is_own ? "You" : sov.leader.name}
                  </strong>{" "}
                  {sov.leader.current && `${percent(sov.leader.current.share)}%`}
                  {sov.leader_within_noise && <span className="muted"> · within noise</span>}
                </dd>
              </div>
            )}
          </dl>
          <div className={styles.grid}>
            <Snapshot sov={sov} latest={latest} />
            <div>
              {sov.weeks.length < 2 ? (
                <>
                  <p className={styles.label}>Trend · weekly snapshots</p>
                  <p className="muted">Trend appears after the second weekly snapshot.</p>
                </>
              ) : (
                <TrendToggle
                  title={<p className={styles.label}>Trend · weekly snapshots</p>}
                  chart={
                    <>
                      <div className="scroll" role="group" aria-label="Trend chart" tabIndex={0}>
                        <TrendChart sov={sov} />
                      </div>
                      <Legend sov={sov} />
                    </>
                  }
                  table={<TrendTable sov={sov} />}
                />
              )}
              {sov.earlier_left_out && (
                <p className="muted">
                  Earlier weeks counted other engines, so they are left out rather than compared.
                </p>
              )}
            </div>
          </div>
        </>
      )}
      <h3>Where they win</h3>
      <p className="muted">Prompts where a competitor appears and you don’t:</p>
      {wins === "error" ? (
        failed
      ) : wins.wins.length === 0 ? (
        <p className="muted">{wins.week ? "None in the latest week." : "Not measured yet."}</p>
      ) : (
        <ul className={styles.wins}>
          {wins.wins.map((w) => (
            <li key={w.prompt_id}>
              {w.question}{" "}
              <span className="muted" title={w.engines.map((e) => ENGINE_NAMES[e] ?? e).join(", ")}>
                → {w.competitors.join(", ")}
              </span>
            </li>
          ))}
        </ul>
      )}
      <Info label="What Share of Voice means" text>
        Share of Voice = share of your tracked AI answers that name each brand. It is not website
        traffic: Kyro can’t see a competitor’s real AI traffic. Branded questions are excluded.
      </Info>
    </Section>
  );
}

/** The arrow says the direction; the colour only comes when the bands stop overlapping. */
function Change({
  points,
  change,
  weeks,
}: {
  points: number | null;
  change: string | null;
  weeks?: number;
}) {
  if (points === null || change === null)
    return <span className="muted">change after the second week</span>;
  const tone = change === "up" ? styles.up : change === "down" ? styles.down : "muted";
  return (
    <span
      className={tone}
      title={changeText(points, change as "up" | "down" | "within_noise") ?? undefined}
    >
      {points > 0 ? "▲ " : points < 0 ? "▼ " : ""}
      {points === 0 ? "no change" : `${Math.abs(points)} ${Math.abs(points) === 1 ? "pt" : "pts"}`}
      {weeks && ` in ${weeks} weeks`}
      {weeks && change === "within_noise" && points !== 0 && " · within noise"}
    </span>
  );
}

/** One colour per brand on the lines and their legend. Yours is always the first one. */
function colourOf(sov: ShareOfVoice, business: ShareOfVoice["businesses"][number]) {
  if (business.is_own) return LINE_COLOURS[0];
  const place = sov.businesses.filter((b) => !b.is_own).indexOf(business);
  return LINE_COLOURS[1 + (place % (LINE_COLOURS.length - 1))];
}

/** Also on the dashboard (FR-8.1). */
export function Snapshot({ sov, latest }: { sov: ShareOfVoice; latest: string }) {
  const shown = sov.businesses.filter((b) => b.current);
  const top = scaleTop(shown.map((b) => b.current?.high ?? 0));
  const at = (share: number) => `${Math.min(100, (share / top) * 100)}%`;
  const n = shown[0]?.current?.n ?? 0;
  return (
    <div>
      <p className={styles.label}>Now · {weekLabel(latest)} snapshot</p>
      <ul className={styles.bars}>
        {shown.map((b) => {
          const c = b.current!;
          return (
            <li
              key={b.competitor_id ?? "you"}
              className={`${styles.bar_row} ${b.is_own ? styles.you : ""}`}
            >
              <div className="row">
                <i className={styles.swatch} style={{ background: colourOf(sov, b) }} />
                <span>{b.is_own ? `You (${b.name})` : b.name}</span>
                <strong className="push">{percent(c.share)}%</strong>
                <Change points={b.change_points} change={b.change} />
              </div>
              <div
                className={styles.track}
                role="img"
                aria-label={`${b.name}: ${percent(c.share)}%, ${c.k} of ${c.n} answers, 95% band ${percent(c.low)} to ${percent(c.high)}%`}
              >
                <i style={{ width: at(c.share), background: colourOf(sov, b) }} />
                <u style={{ left: at(c.low) }} />
                <u style={{ left: at(c.high) }} />
              </div>
            </li>
          );
        })}
      </ul>
      <Info label="How to read this chart" text>
        Bar = share of {n} tracked answers that name the brand. Bracket = 95% confidence band. A
        change counts only when the brackets stop overlapping.
      </Info>
    </div>
  );
}

function TrendChart({ sov }: { sov: ShareOfVoice }) {
  const W = 640;
  const H = 300;
  const [L, R, T, B] = [44, 150, 14, 34];
  const weeks = sov.weeks;
  const top = scaleTop(sov.businesses.flatMap((b) => b.series.map((p) => p?.share ?? 0)));
  const x = (i: number) => L + (i * (W - L - R)) / Math.max(1, weeks.length - 1);
  const y = (share: number) => T + (1 - share / top) * (H - T - B);
  const steps = Math.round(top * 10);
  const ticks = Array.from({ length: steps + 1 }, (_, i) => i / 10);
  return (
    <svg
      viewBox={`0 0 ${W} ${H}`}
      className={styles.chart}
      role="img"
      aria-label={`Share of AI answers per brand, weekly, ${weekLabel(weeks[0]!)} to ${weekLabel(weeks.at(-1)!)}. The table view lists every value.`}
    >
      {ticks.map((t) => (
        <g key={t}>
          <line x1={L} x2={W - R} y1={y(t)} y2={y(t)} className={styles.grid_line} />
          <text x={L - 6} y={y(t) + 4} textAnchor="end" className={styles.axis}>
            {percent(t)}%
          </text>
        </g>
      ))}
      {weeks.map((w, i) =>
        (weeks.length - 1 - i) % (weeks.length > 5 ? 2 : 1) ? null : (
          <text key={w} x={x(i)} y={H - 10} textAnchor="middle" className={styles.axis}>
            {weekLabel(w)}
          </text>
        ),
      )}
      {sov.markers.map((m) => {
        const i = weeks.findIndex((w) => w > m.changed_on);
        const at = i < 0 ? weeks.length - 1 : Math.max(0, i - 0.5);
        return (
          <g key={`${m.engine}-${m.changed_on}-${m.to_model}`}>
            <line x1={x(at)} x2={x(at)} y1={T} y2={H - B} className={styles.marker} />
            <text x={x(at) + 4} y={T + 10} className={styles.axis}>
              {ENGINE_NAMES[m.engine] ?? m.engine} model update
            </text>
          </g>
        );
      })}
      {sov.businesses.map((b) => {
        const points = b.series
          .map((p, j) => (p ? `${x(j)},${y(p.share)}` : null))
          .filter(Boolean)
          .join(" ");
        const last = b.series.findLastIndex((p) => p);
        return (
          <g key={b.competitor_id ?? "you"}>
            <polyline
              points={points}
              fill="none"
              stroke={colourOf(sov, b)}
              strokeWidth={b.is_own ? 3 : 2}
            />
            {last >= 0 && (
              <text x={x(last) + 8} y={y(b.series[last]!.share) + 4} className={styles.axis}>
                {b.is_own ? "You" : b.name} {percent(b.series[last]!.share)}%
              </text>
            )}
          </g>
        );
      })}
    </svg>
  );
}

function Legend({ sov }: { sov: ShareOfVoice }) {
  return (
    <p className={styles.legend} aria-hidden="true">
      {sov.businesses.map((b) => (
        <span key={b.competitor_id ?? "you"}>
          <i className={styles.swatch} style={{ background: colourOf(sov, b) }} />{" "}
          {b.is_own ? "You" : b.name}
        </span>
      ))}
    </p>
  );
}

function TrendTable({ sov }: { sov: ShareOfVoice }) {
  return (
    <div className="scroll">
      <table>
        <caption className="hidden-text">Share of AI answers per brand and week</caption>
        <thead>
          <tr>
            <th scope="col">Week</th>
            {sov.businesses.map((b) => (
              <th key={b.competitor_id ?? "you"} scope="col">
                {b.is_own ? "You" : b.name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {sov.weeks.map((w, j) => (
            <tr key={w}>
              <th scope="row">{weekLabel(w)}</th>
              {sov.businesses.map((b) => {
                const p = b.series[j];
                return (
                  <td key={b.competitor_id ?? "you"}>
                    {p ? `${percent(p.share)}% (${p.k} of ${p.n})` : "Not counted"}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function GapsSection({ brand, gaps, showCompleted, keys }: Props) {
  const head = {
    id: "gaps",
    title: "Topic gaps",
    sub: "Subjects competitors cover that you don’t",
  };
  if (gaps === "error")
    return (
      <Section {...head} badge="–">
        {failed}
      </Section>
    );
  if ("name" in gaps)
    return (
      <Section {...head} badge={<Icon name="lock" size={14} />}>
        <p className="muted">
          Topic gaps start on {gaps.name ?? "a paid plan"}.{" "}
          <Link href="/settings?tab=billing">See plans</Link>
        </p>
      </Section>
    );
  const completed = (s: string | null) => s === "done" || s === "verified";
  const shown = gaps.gaps.filter((g) => showCompleted || (g.status ?? "open") === "open");
  const hidden = gaps.gaps.length - shown.length;
  return (
    <Section
      {...head}
      badge={shown.length}
      refresh={<RefreshButton brand={brand.id} section="topic_gaps" idempotencyKey={keys.gaps} />}
    >
      {gaps.state === "not_counted" ? (
        <p className="muted">
          Not counted yet. Topic gaps appear after a competitor’s site is read.
        </p>
      ) : gaps.state === "too_few_pages" ? (
        <p className="muted">
          Too few pages to compare topics: Kyro read {gaps.own_pages} of your pages and{" "}
          {gaps.competitor_pages} competitor pages. It needs at least one of yours and six of
          theirs.
        </p>
      ) : (
        <>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  <th scope="col">Topic</th>
                  <th scope="col">Competitors covering it</th>
                  <th scope="col">Your coverage</th>
                  <th scope="col">Action</th>
                </tr>
              </thead>
              <tbody>
                {shown.map((g) => (
                  <tr key={g.id}>
                    <td title={g.pages[0]}>
                      <strong>{g.topic}</strong>
                    </td>
                    <td>{g.competitors.join(", ")}</td>
                    <td title={g.nearest_page ?? undefined}>
                      {g.coverage === "partial" ? "Partial" : "None"}
                    </td>
                    <td>
                      {g.task_id && g.status && g.status !== "open" ? (
                        <div className="row">
                          <StatusTag status={g.status} />
                          {g.status !== "verified" && (
                            <MarkDone
                              brand={brand.id}
                              task={g.task_id}
                              topic={g.topic}
                              done={completed(g.status)}
                            />
                          )}
                        </div>
                      ) : (
                        <OptimizeButton brand={brand.id} gap={g.id} topic={g.topic} />
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {shown.length === 0 && <p className="muted">No open topic gaps.</p>}
        </>
      )}
      <p className="muted">
        <a href={showCompleted ? "/competitors#gaps" : "/competitors?completed=1#gaps"}>
          {showCompleted ? "Hide completed" : `Show completed${hidden ? ` (${hidden})` : ""}`}
        </a>{" "}
      </p>
    </Section>
  );
}
