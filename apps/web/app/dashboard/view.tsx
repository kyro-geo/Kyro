import Link from "next/link";
import type { ReactNode } from "react";

import { AskAgain } from "@/app/setup/ask-again";
import { Heading } from "@/components/info";
import { PRIORITY_ORDER, PriorityTag } from "@/components/tags";
import type {
  Brand,
  EngineScore,
  OptTask,
  Result,
  ShareOfVoice,
  SiteReadiness,
  Visibility,
} from "@/lib/api";
import { date, questionError, scanError } from "@/lib/words";

import styles from "./dashboard.module.css";
import { type Engine, NamedBoard } from "./named-board";

type Props = {
  brand: Brand;
  /** Every engine of the plan that was asked, in the plan's order. */
  scores: EngineScore[] | "error";
  /** The Combined Visibility Index and its parts (FR-2.3). */
  visibility: Visibility | "error";
  /** Null on a plan without Share of Voice. */
  sov?: ShareOfVoice | "error" | null;
  /** Claims in the answers that the website contradicts (FR-2.13). */
  contradicted?: number;
  results: Result[] | "error";
  readiness: SiteReadiness | "checking" | "error" | null;
  /** The engines that were asked, in the plan's order: the columns of the board. */
  engines?: Engine[];
  /** Whether the plan asks every week; null when the plan could not be read. */
  weekly?: boolean | null;
  /** How many answers were asked for this week, re-runs included. */
  probes?: { runs: number; questions: number; engines: number } | null;
  /** The owner's tasks, for Fix first. */
  tasks?: OptTask[];
  /** The tracked competitors, for Top 5 Competitors. */
  competitors?: Rival[];
  /** The Google cards (FR-8.1: at the top) and graphs (below the measurements). */
  googleCards?: ReactNode;
  googleChannels?: ReactNode;
  googleDetails?: ReactNode;
  /** "Did the changes work?" (FR-8.1, FR-8.8); null on plans without Results. */
  changes?: ReactNode;
  /** The heading: "Dashboard", or the report's title (FR-8.3). */
  title?: string;
  /** Buttons beside the heading, such as Export PDF. */
  actions?: ReactNode;
};

/** What a search data provider estimates, when one is switched on. Never guessed (BR-42). */
type Estimate = { keywords: string; common: number; traffic: string };
export type Rival = { id: string; domain: string; share?: number; estimate?: Estimate };

/** Draws only what is stored. A number that is missing is named as missing (BR-42). */
export function DashboardView({
  brand,
  scores,
  visibility,
  sov = null,
  contradicted = 0,
  results,
  readiness,
  engines = [],
  weekly,
  probes = null,
  tasks = [],
  competitors = [],
  googleCards,
  googleChannels,
  googleDetails,
  changes,
  title = "Dashboard",
  actions,
}: Props) {
  const asOf = visibility !== "error" && visibility.index ? visibility.computed_at : null;
  return (
    <>
      <div className="row">
        <div>
          <h1>{title}</h1>
          <p className="muted">
            Your AI visibility and where your visitors come from
            {asOf && ` · data as of ${date(asOf)}`}
          </p>
        </div>
        {actions && <div className="push">{actions}</div>}
      </div>
      {googleCards}
      <div className={`${styles.columns} ${styles.main}`}>
        <section className="card" aria-label="Your score">
          <IndexCard visibility={visibility} hidden={brand.results_hidden} />
          <hr />
          <ReadinessCard brand={brand} readiness={readiness} />
        </section>
        <Named results={results} engines={engines} hidden={brand.results_hidden} />
      </div>
      <div className={styles.columns}>
        <EnginesCard brand={brand} scores={scores}>
          {probes && probes.runs > 0 && (
            <>
              <strong>{probes.runs} probes this week</strong> ({probes.questions} questions ×{" "}
              {probes.engines} {probes.engines === 1 ? "engine" : "engines"}
              {probes.runs > probes.questions * probes.engines &&
                ", plus re-runs for answers that flip"}
              ). About 93 per group are needed to confirm a 30% to 50% change.{" "}
            </>
          )}
          {weekly === false && "Free plan: your questions are asked once. "}
          Asked through the engine makers’ official APIs: the apps can answer differently.
        </EnginesCard>
        {googleChannels}
      </div>
      <div className={styles.columns}>
        {sov ? (
          <VoiceCard sov={sov} />
        ) : (
          <NamedInstead results={results} hidden={brand.results_hidden} />
        )}
        {changes ?? <FixFirst readiness={readiness} tasks={tasks} />}
      </div>
      {contradicted > 0 && (
        <p className={`note info ${styles.flat}`}>
          Accuracy: {contradicted} {contradicted === 1 ? "claim" : "claims"} AI makes about you{" "}
          {contradicted === 1 ? "is" : "are"} contradicted by your website.{" "}
          <Link href="/queries?tab=accuracy">Review in AI Queries</Link>
        </p>
      )}
      {googleDetails}
      {changes && (
        <div className={styles.columns}>
          <TopCompetitors sov={sov} competitors={competitors} />
          <FixFirst readiness={readiness} tasks={tasks} />
        </div>
      )}
    </>
  );
}

function Failed({ what }: { what: string }) {
  return (
    <p className="note error" role="alert">
      We could not load {what}. Reload the page to try again.
    </p>
  );
}

const PART_NAMES = { readiness: "website readiness", google: "Google presence" } as const;
const both = (names: string[]) => names.join(" and ");
const weight = (value: number) => value.toFixed(2);

/** FR-2.3: the index from the parts that exist. A missing part is named, never guessed (D-115). */
function IndexCard({ visibility, hidden }: { visibility: Props["visibility"]; hidden: boolean }) {
  if (visibility === "error")
    return (
      <section aria-labelledby="index">
        <h2 id="index">Combined Visibility Index</h2>
        <Failed what="the index" />
      </section>
    );
  const { index, measured, readiness, google, weights, missing, engines, left_out } = visibility;
  const part = (share: number, name: string, value: number | null) =>
    `${weight(share)} × ${name} (${value === null ? "not measured" : Math.round(value)})`;
  return (
    <section aria-labelledby="index">
      <Heading id="index" title="Combined Visibility Index">
        {index && (
          <>
            <IndexChange visibility={visibility} />
            <p>
              95% band {Math.round(index.low)}–{Math.round(index.high)}, the coloured part of the
              scale · across {both(engines)}
              {left_out.length > 0 &&
                `. Not in it, because this week has no score yet: ${both(left_out)}`}
            </p>
          </>
        )}
        <p>
          CVI = {part(weights.measured, "Measured", measured)} +{" "}
          {part(weights.readiness, "Readiness", readiness)} +{" "}
          {part(weights.google, "Google presence", google)}
        </p>
        {missing.length > 0 && (
          <p>
            <strong>
              {missing
                .map((name) => PART_NAMES[name].replace(/^./, (l) => l.toUpperCase()))
                .join(" and ")}{" "}
              unavailable.
            </strong>{" "}
            {missing.includes("google") && "Kyro does not measure your place in Google yet. "}
            The weight of {both(missing.map((name) => PART_NAMES[name]))} is spread over the other{" "}
            {missing.length === 1 ? "parts" : "part"}.
          </p>
        )}
        <p>The weights are a starting point. They have not been tested against results.</p>
      </Heading>
      <Gauge index={index} hidden={hidden} />
      {index ? (
        <Moved visibility={visibility} />
      ) : (
        <p className="muted">
          {hidden
            ? "The answers behind the index are older than the history your plan shows."
            : "The index starts with the first measured answers."}
          {readiness !== null && (
            <>
              {" "}
              {hidden ? "Shown now" : "Until then"}:{" "}
              <strong>Readiness (estimate) {Math.round(readiness)} / 100</strong>.
            </>
          )}
        </p>
      )}
    </section>
  );
}

const points = (visibility: Visibility) =>
  Math.round(visibility.index!.value) - Math.round(visibility.previous!.value);

/** The change in one line; what it means is behind the card's i. */
function Moved({ visibility }: { visibility: Visibility }) {
  const { previous, change } = visibility;
  if (!previous || !change) return null;
  const by = points(visibility);
  const noise = change === "within_noise";
  return (
    <p>
      <strong className={noise ? styles.noise : undefined}>
        {(noise ? by > 0 : change === "up") ? "▲ " : (noise ? by < 0 : true) ? "▼ " : ""}
        {by > 0 ? "+" : ""}
        {by} vs last week{noise && " · within noise"}
      </strong>
    </p>
  );
}

/** Algorithm 2: up or down only when the two bands do not overlap. */
function IndexChange({ visibility }: { visibility: Visibility }) {
  const { previous, change } = visibility;
  if (!previous || !change)
    return <p>No earlier week with the same engines and parts to compare with yet.</p>;
  return change === "within_noise" ? (
    <p>The band overlaps last week’s, so this is not yet a confirmed change.</p>
  ) : (
    <p>The bands of the two weeks do not overlap.</p>
  );
}

function EnginesCard({
  brand,
  scores,
  children,
}: {
  brand: Brand;
  scores: Props["scores"];
  children: ReactNode;
}) {
  const asked = scores === "error" ? [] : scores;
  const lost = asked.filter(
    ({ progress: p }) => p.waiting <= p.lost && p.lost + p.failed + p.unread,
  );
  return (
    <section className="card" aria-labelledby="engines">
      <Heading id="engines" title="Measured Score per engine">
        <p>{children}</p>
        <p>Alerts fire only when a new Wilson interval does not overlap the previous one.</p>
      </Heading>
      {scores === "error" ? (
        <Failed what="your scores" />
      ) : !asked.length && brand.results_hidden ? (
        <p className="muted">The scores are hidden on your plan.</p>
      ) : !asked.length ? (
        <p className="muted">
          Your questions have not been asked, so there is no score.{" "}
          <Link href="/setup?step=questions">Check your questions</Link>
        </p>
      ) : (
        <>
          <ul className={styles.engines}>
            {asked.map((score) => (
              <li key={score.engine}>
                <EngineRow score={score} />
              </li>
            ))}
          </ul>
          {lost.length > 0 && <AskAgain brand={brand.id} label="Ask the missing questions again" />}
        </>
      )}
    </section>
  );
}

function EngineRow({ score }: { score: EngineScore }) {
  const { progress, measured, low, high, answers } = score;
  const name = score.engine_name;
  if (progress.waiting > progress.lost) {
    const done = progress.questions - progress.waiting;
    return (
      <div role="status">
        <p className="row">
          <strong>{name}</strong>
          <span className="muted push">
            Asking: {done} of {progress.questions} questions finished
          </span>
        </p>
        <Bar share={done / progress.questions} />
        <p className="muted">This page updates by itself. You can close it and come back.</p>
      </div>
    );
  }
  const missing = progress.lost + progress.failed + progress.unread;
  return (
    <>
      <p className="row">
        <strong>{name}</strong>
        {measured != null && low != null && high != null ? (
          <>
            <span className="muted">
              95% band {Math.round(low)}–{Math.round(high)} · {answers}{" "}
              {answers === 1 ? "probe" : "probes"}
            </span>
            <strong className="push">{Math.round(measured)}</strong>
          </>
        ) : (
          <span className="muted push">Not measured yet</span>
        )}
      </p>
      {measured != null && <Bar share={measured / 100} />}
      {measured != null && score.previous && score.change !== "within_noise" && (
        <Change score={score} previous={score.previous} />
      )}
      {score.previous_model_id && score.model_id && score.previous_model_id !== score.model_id && (
        <p className="muted">
          The model changed from {score.previous_model_id} to {score.model_id}, which can move the
          score by itself.
        </p>
      )}
      {missing > 0 && (
        <p className="muted">
          {measured == null && progress.unread > 0
            ? `${progress.unread} of ${progress.answered} answers could not be read, so there is no score. `
            : `${missing} of ${progress.questions} questions ${missing === 1 ? "has" : "have"} no result. `}
          {questionError(progress.failure_codes[0])}
        </p>
      )}
    </>
  );
}

function VoiceCard({ sov }: { sov: ShareOfVoice | "error" }) {
  const shown = sov === "error" ? [] : sov.businesses.filter((b) => b.current);
  const you = shown.find((b) => b.is_own);
  const rows = you ? [you, ...shown.filter((b) => !b.is_own)] : [];
  const percent = (share: number) => Math.round(share * 100);
  const overlap = rows.find(
    (b) =>
      !b.is_own && b.current!.share > you!.current!.share && b.current!.low <= you!.current!.high,
  );
  return (
    <section className="card" aria-labelledby="voice">
      <div className="row">
        <h2 id="voice">Share of voice vs competitors</h2>
        {you && <span className="muted push">{you.current!.n} answers · 95% bands</span>}
      </div>
      {sov === "error" ? (
        <Failed what="your share of voice" />
      ) : !you ? (
        <p className="muted">
          Not measured yet. It appears after the first full week of answers from every engine of
          your plan.
        </p>
      ) : (
        <>
          <ul className={styles.parts}>
            {rows.map((b) => (
              <li key={b.competitor_id ?? "you"} className={styles.voice}>
                <span>{b.is_own ? "You" : b.name}</span>
                <Bar share={b.current!.share} />
                <strong>{percent(b.current!.share)}%</strong>
                <span className="muted">
                  ({percent(b.current!.low)}–{percent(b.current!.high)})
                </span>
              </li>
            ))}
          </ul>
          {overlap && (
            <p className="muted">
              Your band overlaps {overlap.name}, so you are not clearly behind.
            </p>
          )}
          {rows.length === 1 && (
            <p className="muted">
              <Link href="/competitors">Add a competitor</Link> to compare your share with theirs.
            </p>
          )}
        </>
      )}
    </section>
  );
}

/** Measured share of answers for each rival. Search estimates only when a provider gives them. */
function TopCompetitors({ sov, competitors }: { sov: Props["sov"]; competitors: Rival[] }) {
  const shares = new Map(
    sov && sov !== "error"
      ? sov.businesses.map((b) => [b.competitor_id, b.current?.share ?? null])
      : [],
  );
  const rows = competitors
    .map((c) => ({ ...c, share: c.share ?? shares.get(c.id) ?? null }))
    .sort((a, b) => (b.share ?? -1) - (a.share ?? -1))
    .slice(0, 5);
  const estimated = rows.some((c) => c.estimate);
  return (
    <section className="card" aria-labelledby="top-competitors">
      <div className="row">
        <Heading id="top-competitors" title="Top 5 Competitors">
          {estimated && "Keywords, common keywords and traffic are estimates from search data. "}
          “of AI answers” is measured from your tracked questions.
        </Heading>
        {estimated && <span className="tag success push">Estimated from Google rankings</span>}
      </div>
      {rows.length === 0 ? (
        <p className="muted">No competitors yet.</p>
      ) : (
        <ol className={styles.rivals}>
          {rows.map((c, i) => (
            <li key={c.id}>
              <span className={styles.place} aria-hidden="true">
                {i + 1}
              </span>
              <div>
                <strong>{c.domain}</strong>
                {c.estimate && (
                  <div className="muted">
                    {c.estimate.keywords} keywords · {c.estimate.common} common
                  </div>
                )}
              </div>
              <div className={styles.figures}>
                {c.estimate && (
                  <>
                    <strong>{c.estimate.traffic}</strong>
                    <div className="muted">est. traffic</div>
                  </>
                )}
                <div className="muted">
                  {c.share === null
                    ? "Not measured yet"
                    : `${Math.round(c.share * 100)}% of AI answers`}
                </div>
              </div>
            </li>
          ))}
        </ol>
      )}
      <p className="muted">
        <Link href="/competitors">Open Competitors</Link>
      </p>
    </section>
  );
}

/** UC-24: a change is named only when the bands do not overlap (Algorithm 2). */
function Change({
  score,
  previous,
}: {
  score: EngineScore;
  previous: NonNullable<EngineScore["previous"]>;
}) {
  const since = `week of ${date(previous.week)}`;
  const before = `${Math.round(previous.measured)} (band ${Math.round(previous.low)}–${Math.round(previous.high)})`;
  return (
    <p className="muted">
      {score.change === "within_noise"
        ? `Within noise: the bands overlap with the ${since}, ${before}.`
        : `${score.change === "up" ? "Up" : "Down"} beyond noise since the ${since}, ${before}: the bands do not overlap.`}
    </p>
  );
}

/** The score and the range it probably lies in, on a scale that stands up like a level. */
function Gauge({ index, hidden }: { index: Visibility["index"]; hidden: boolean }) {
  if (!index)
    return (
      <div className={styles.gauge}>
        <p>{hidden ? "Hidden on your plan" : "Not measured yet"}</p>
        <div className={styles.level} aria-hidden="true" />
      </div>
    );
  const [value, low, high] = [index.value, index.low, index.high].map(Math.round) as [
    number,
    number,
    number,
  ];
  return (
    <div className={styles.gauge}>
      <div>
        <strong>{value}</strong>
        <span>/ 100</span>
      </div>
      <div className={styles.level} aria-hidden="true">
        <i style={{ bottom: `${low}%`, height: `${high - low}%` }} />
        <b style={{ bottom: `${value}%` }} />
        <span>100</span>
        <span>50</span>
        <span>0</span>
      </div>
    </div>
  );
}

function Bar({ share, low = false }: { share: number; low?: boolean }) {
  return (
    <div className={`bar ${low ? "low" : ""}`} aria-hidden="true">
      <span style={{ width: `${Math.round(share * 100)}%` }} />
    </div>
  );
}

const PARTS = [
  ["content", "Content Quality"],
  ["relevance", "Relevance"],
  ["entity", "Brand Clarity"],
  ["faq", "FAQ Coverage"],
  ["access", "Structured Data"],
] as const;

function ReadinessCard({ brand, readiness }: { brand: Brand; readiness: Props["readiness"] }) {
  return (
    <section aria-labelledby="readiness">
      <h2 id="readiness">Readiness breakdown</h2>
      {readiness === "error" ? (
        <Failed what="the readiness check" />
      ) : readiness === "checking" ? (
        <p role="status">Checking your pages…</p>
      ) : readiness === null ? (
        <>
          <p>Not checked yet.</p>
          <p className="muted">
            {brand.crawl?.status === "failed"
              ? scanError(brand.crawl.error_code)
              : "Kyro is still reading your website."}
          </p>
        </>
      ) : (
        <ReadinessBody report={readiness} />
      )}
    </section>
  );
}

function ReadinessBody({ report }: { report: SiteReadiness }) {
  return (
    <>
      <ul className={styles.parts}>
        {PARTS.map(([id, name]) => {
          const checks = report.checks.filter((check) => check.category === id);
          const points = checks.reduce((sum, check) => sum + check.points, 0);
          const most = checks.reduce((sum, check) => sum + check.max_points, 0);
          return (
            <li key={id}>
              <span>{name}</span>
              <Bar share={most ? points / most : 0} low={points < most / 2} />
              <strong title={`${round(points)} of ${round(most)} points`}>
                {most ? Math.round((points / most) * 100) : "–"}
              </strong>
            </li>
          );
        })}
      </ul>
      <p>
        <Link href="/scan">View all checks</Link>
      </p>
    </>
  );
}

const round = (points: number) => Math.round(points * 10) / 10;

/** Who appears in the answers, the customer included, counted once for each answer. */
function NamedInstead({ results, hidden }: { results: Props["results"]; hidden: boolean }) {
  let body: ReactNode;
  const read = results === "error" ? [] : results.filter((result) => result.read);
  if (results === "error") body = <Failed what="the businesses" />;
  else if (!read.length) body = <p>{hidden ? "Hidden on your plan." : "Not measured yet."}</p>;
  else {
    const counts = new Map<string, { answers: number; own: boolean }>();
    for (const result of read)
      for (const { name, is_own } of result.businesses) {
        const known = counts.get(name);
        counts.set(name, { answers: (known?.answers ?? 0) + 1, own: is_own });
      }
    const top = [...counts].sort(([, a], [, b]) => b.answers - a.answers).slice(0, 8);
    body = top.length ? (
      <>
        <ul className={styles.parts}>
          {top.map(([name, { answers, own }]) => (
            <li key={name}>
              <span>
                {name} {own && <span className="tag">You</span>}
              </span>
              <Bar share={answers / read.length} />
              <strong>
                {answers}
                <small> of {read.length}</small>
              </strong>
            </li>
          ))}
        </ul>
      </>
    ) : (
      <p>The answers named no business.</p>
    );
  }
  return (
    <section className="card" aria-labelledby="named">
      <Heading id="named" title="Who the answers name">
        Number of answers that name each business, over every engine that was asked.
      </Heading>
      {body}
    </section>
  );
}

/** Where each kind of task is done. */
const TASK_HREF = (task: OptTask) =>
  task.module === "blog_writer"
    ? `/blog-writer?topic=${task.id}`
    : task.module === "off_site"
      ? "/offsite#gaps"
      : `/improve?task=${task.id}`;

function FixFirst({ readiness, tasks }: { readiness: Props["readiness"]; tasks: OptTask[] }) {
  const open = tasks
    .filter((task) => task.status === "open" || task.status === "in_progress")
    .sort((a, b) => (PRIORITY_ORDER[a.priority] ?? 3) - (PRIORITY_ORDER[b.priority] ?? 3))
    .slice(0, 3);
  if (open.length)
    return (
      <section className="card" aria-labelledby="fix">
        <h2 id="fix">Fix first</h2>
        <ol className={styles.fixes}>
          {open.map((task) => (
            <li key={task.id}>
              <PriorityTag priority={task.priority} />
              <span className={styles.task}>{task.title}</span>
              <Link href={TASK_HREF(task)} aria-label={`Open: ${task.title}`}>
                Open
              </Link>
            </li>
          ))}
        </ol>
      </section>
    );
  const report = readiness && typeof readiness === "object" ? readiness : null;
  const fixes = (report?.checks ?? [])
    .map((check) => ({ ...check, lost: check.max_points - check.points }))
    .filter((check) => check.lost >= 0.5)
    .sort((a, b) => b.lost - a.lost)
    .slice(0, 4);
  return (
    <section className="card" aria-labelledby="fix">
      <Heading id="fix" title="Fix first">
        Ordered by the readiness points that are missing. A fix makes your pages easier to find and
        quote. It does not promise that an assistant will name you.
      </Heading>
      {!report ? (
        <p>Kyro lists the first fixes when your website has been checked.</p>
      ) : !fixes.length ? (
        <p>Every check passes.</p>
      ) : (
        <>
          <ol className={styles.fixes}>
            {fixes.map((check) => (
              <li key={check.id}>
                <div>
                  <strong>{check.label}</strong>
                  <br />
                  <span className="muted">{check.detail}</span>
                </div>
                <Link href="/improve" aria-label={`Open Improve Pages: ${check.label}`}>
                  Open
                </Link>
              </li>
            ))}
          </ol>
        </>
      )}
    </section>
  );
}

const SHOWN = 10;

/** The main board: where the answers name the business, question by question. */
function Named({
  results,
  engines,
  hidden,
}: {
  results: Props["results"];
  engines: Engine[];
  hidden: boolean;
}) {
  const questions = results === "error" ? [] : [...new Set(results.map((r) => r.prompt_id))];
  const shown = new Set(questions.slice(0, SHOWN));
  return (
    <section className="card" aria-labelledby="questions">
      <Heading id="questions" title="Where you are named">
        A dark tile is an answer that names your business. A light tile does not. An empty tile has
        no answer yet. Press a tile to read the answer and its sources.
      </Heading>
      {results === "error" ? (
        <Failed what="the answers" />
      ) : !results.length ? (
        <p>{hidden ? "The answers are hidden on your plan." : "No question has been asked yet."}</p>
      ) : (
        <>
          <NamedBoard results={results.filter((r) => shown.has(r.prompt_id))} engines={engines} />
          <p>
            <Link href="/queries">
              {questions.length > SHOWN
                ? `See all ${questions.length} questions`
                : "Open AI Queries"}
            </Link>
          </p>
        </>
      )}
    </section>
  );
}
