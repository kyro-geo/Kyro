import Link from "next/link";
import type { ReactNode } from "react";

import { AskAgain } from "@/app/setup/ask-again";
import { Snapshot } from "@/app/competitors/view";
import type {
  Brand,
  EngineScore,
  Result,
  ShareOfVoice,
  SiteReadiness,
  Visibility,
} from "@/lib/api";
import { date, dateTime, questionError, scanError } from "@/lib/words";

import styles from "./dashboard.module.css";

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
  /** The engine whose answers are listed. Null before any question. */
  engine?: Engine | null;
  /** Whether the plan asks every week; null when the plan could not be read. */
  weekly?: boolean | null;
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

type Engine = { name: string };
const ANY_ENGINE: Engine = { name: "the AI engine" };

/** Draws only what is stored. A number that is missing is named as missing (BR-42). */
export function DashboardView({
  brand,
  scores,
  visibility,
  sov = null,
  contradicted = 0,
  results,
  readiness,
  engine,
  weekly,
  googleCards,
  googleChannels,
  googleDetails,
  changes,
  title = "Dashboard",
  actions,
}: Props) {
  const { name } = engine ?? ANY_ENGINE;
  const asOf = visibility !== "error" && visibility.index ? visibility.computed_at : null;
  return (
    <>
      <div className="row">
        <div>
          <h1>{title}</h1>
          <p className="muted">
            How often AI assistants name you, and how ready your website is
            {asOf && ` · data as of ${dateTime(asOf)}`}
          </p>
        </div>
        {actions && <div className="push">{actions}</div>}
      </div>
      {googleCards}
      <div className={styles.columns}>
        <div className={styles.stack}>
          <IndexCard visibility={visibility} />
          <ReadinessCard brand={brand} readiness={readiness} />
        </div>
        <div className={styles.stack}>
          <EnginesCard brand={brand} scores={scores}>
            {weekly === true && "Each question is asked once a week on every engine of your plan. "}
            {weekly === false && "Free plan: your questions are asked once. "}
            {engine
              ? "The answers come from the engine makers’ official APIs with web search on. The apps your customers use can answer differently, and each answer can change from day to day."
              : "The answers come from the engine maker’s official API with web search on. The engine’s own app can answer differently, and each answer can change from day to day."}
          </EnginesCard>
          {googleChannels}
        </div>
      </div>
      <div className={styles.columns}>
        {sov ? <VoiceCard sov={sov} /> : <NamedInstead results={results} name={name} />}
        {changes ?? <FixFirst readiness={readiness} />}
      </div>
      {contradicted > 0 && (
        <p className={`note info ${styles.flat}`}>
          Accuracy: {contradicted} {contradicted === 1 ? "claim" : "claims"} AI makes about you{" "}
          {contradicted === 1 ? "is" : "are"} contradicted by your website.{" "}
          <Link href="/queries?tab=accuracy">Review in AI Queries</Link>
        </p>
      )}
      {googleDetails}
      {changes && <FixFirst readiness={readiness} />}
      <Questions results={results} name={name} />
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
function IndexCard({ visibility }: { visibility: Props["visibility"] }) {
  if (visibility === "error")
    return (
      <section className="card" aria-labelledby="index">
        <h2 id="index">Combined Visibility Index</h2>
        <Failed what="the index" />
      </section>
    );
  const { index, measured, readiness, google, weights, missing, engines, left_out } = visibility;
  const part = (share: number, name: string, value: number | null) =>
    `${weight(share)} × ${name} (${value === null ? "not measured" : Math.round(value)})`;
  return (
    <section className="card" aria-labelledby="index">
      <h2 id="index">Combined Visibility Index</h2>
      <Ring value={index?.value ?? null} />
      {!index ? (
        <p className={`muted ${styles.center}`}>
          The index starts with the first measured answers.
          {readiness !== null && (
            <>
              {" "}
              Until then: <strong>Readiness (estimate) {Math.round(readiness)} / 100</strong>.
            </>
          )}
        </p>
      ) : (
        <>
          <IndexChange visibility={visibility} />
          <p className={`muted ${styles.center}`}>
            95% band {Math.round(index.low)}–{Math.round(index.high)} · across {both(engines)}
            {left_out.length > 0 &&
              `. Not in it, because this week has no score yet: ${both(left_out)}`}
          </p>
          <p className={`muted ${styles.center}`}>
            Index = {part(weights.measured, "Measured", measured)} +{" "}
            {part(weights.readiness, "Readiness", readiness)} +{" "}
            {part(weights.google, "Google presence", google)}
          </p>
          {missing.length > 0 && (
            <p className="note">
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
          <p className="muted">
            The weights are a starting point. They have not been tested against results.
          </p>
        </>
      )}
    </section>
  );
}

/** Algorithm 2: up or down only when the two bands do not overlap. */
function IndexChange({ visibility }: { visibility: Visibility }) {
  const { index, previous, change } = visibility;
  if (!index || !previous || !change)
    return (
      <p className={`muted ${styles.center}`}>
        No earlier week with the same engines and parts to compare with yet.
      </p>
    );
  const points = Math.round(index.value) - Math.round(previous.value);
  const moved = `${points > 0 ? "+" : ""}${points} vs the week of ${date(previous.week)}`;
  return change === "within_noise" ? (
    <p className={styles.center}>
      <strong>{moved} · within noise</strong>
      <br />
      <span className="muted">
        The bands of the two weeks overlap, so this is not a confirmed change.
      </span>
    </p>
  ) : (
    <p className={styles.center}>
      <strong>
        {change === "up" ? "▲" : "▼"} {moved}
      </strong>
      <br />
      <span className="muted">The bands of the two weeks do not overlap.</span>
    </p>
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
      <h2 id="engines">Measured Score per engine</h2>
      {scores === "error" ? (
        <Failed what="your scores" />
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
          <details>
            <summary>How this score is made</summary>
            <p className="muted">
              35% how often you are named, 25% how often your website is a source, 20% how early you
              are named, 20% the tone. These weights are a starting point and have not been tested
              against results. The band is the range the real value can be in with this number of
              answers. Models:{" "}
              {asked.map((s) => `${s.engine_name} ${s.model_id ?? "not known yet"}`).join(", ")}.
            </p>
          </details>
        </>
      )}
      <p className="note info">{children}</p>
    </section>
  );
}

function EngineRow({ score }: { score: EngineScore }) {
  const { progress, measured, low, high, answers, mentions } = score;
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
              {answers === 1 ? "answer" : "answers"}, {mentions} {mentions === 1 ? "names" : "name"}{" "}
              you
            </span>
            <strong className="push">{Math.round(measured)}</strong>
          </>
        ) : (
          <span className="muted push">Not measured yet</span>
        )}
      </p>
      {measured != null && <Bar share={measured / 100} />}
      {measured != null && score.previous && <Change score={score} previous={score.previous} />}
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
  const latest = sov === "error" ? undefined : sov.weeks.at(-1);
  const you = sov === "error" ? undefined : sov.businesses.find((b) => b.is_own);
  return (
    <section className="card" aria-labelledby="voice">
      <h2 id="voice">Share of voice vs competitors</h2>
      {sov === "error" ? (
        <Failed what="your share of voice" />
      ) : !latest || !you?.current ? (
        <p className="muted">
          Not measured yet. It appears after the first full week of answers from every engine of
          your plan.
        </p>
      ) : (
        <>
          <Snapshot sov={sov} latest={latest} />
          {you.rank_within_noise && (
            <p className="muted">
              Your band overlaps a competitor’s, so your place among them is not certain.
            </p>
          )}
          {sov.businesses.length === 1 && (
            <p className="muted">Add a competitor to compare your share with theirs.</p>
          )}
        </>
      )}
      <p>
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
  const model =
    score.previous_model_id && score.model_id && score.previous_model_id !== score.model_id
      ? ` The model changed from ${score.previous_model_id} to ${score.model_id}, which can move the score by itself.`
      : "";
  return (
    <p className="muted">
      {score.change === "within_noise"
        ? `Within noise: the bands overlap with the ${since}, ${before}.`
        : `${score.change === "up" ? "Up" : "Down"} beyond noise since the ${since}, ${before}: the bands do not overlap.`}
      {model}
    </p>
  );
}

function Ring({ value }: { value: number | null }) {
  const length = 2 * Math.PI * 60;
  return (
    <div className={styles.ring}>
      <svg viewBox="0 0 144 144" aria-hidden="true">
        <circle cx="72" cy="72" r="60" stroke="var(--color-accent-soft)" />
        {value !== null && value > 0 && (
          <circle
            cx="72"
            cy="72"
            r="60"
            stroke="var(--color-button)"
            strokeDasharray={`${(value / 100) * length} ${length}`}
            transform="rotate(-90 72 72)"
          />
        )}
      </svg>
      <div>
        {value === null ? (
          <span>Not measured yet</span>
        ) : (
          <>
            <strong>{Math.round(value)}</strong>
            <span>/ 100</span>
          </>
        )}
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
  ["access", "Structured Data and Access"],
] as const;

const BANDS = {
  critical: "Critical",
  foundation: "Foundation",
  good: "Good",
  excellent: "Excellent",
};

function ReadinessCard({ brand, readiness }: { brand: Brand; readiness: Props["readiness"] }) {
  return (
    <section className="card" aria-labelledby="readiness">
      <h2 id="readiness">Website readiness</h2>
      <p className="muted">
        A checklist of your own pages. It is an estimate, not a measured result.
      </p>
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
      <p className="row">
        <strong className={styles.points}>{Math.round(report.score)}</strong> / 100
        <span className="tag">{BANDS[report.band]}</span>
      </p>
      <ul className={styles.parts}>
        {PARTS.map(([id, name]) => {
          const checks = report.checks.filter((check) => check.category === id);
          const points = checks.reduce((sum, check) => sum + check.points, 0);
          const most = checks.reduce((sum, check) => sum + check.max_points, 0);
          return (
            <li key={id}>
              <span>{name}</span>
              <Bar share={most ? points / most : 0} low={points < most / 2} />
              <strong>
                {round(points)}
                <small> of {round(most)}</small>
              </strong>
            </li>
          );
        })}
      </ul>
      <details>
        <summary>All checks</summary>
        <ul className={styles.checks}>
          {report.checks.map((check) => (
            <li key={check.id}>
              <strong>{check.label}</strong>{" "}
              {check.max_points
                ? `${round(check.points)} of ${round(check.max_points)} points`
                : "not scored"}
              <br />
              <span className="muted">{check.detail}</span>
            </li>
          ))}
        </ul>
      </details>
      <p className="muted">
        Source: {report.pages_read} {report.pages_read === 1 ? "page" : "pages"} of your website ·
        data as of {dateTime(report.computed_at)}
      </p>
    </>
  );
}

const round = (points: number) => Math.round(points * 10) / 10;

/** Who appears in the answers, the customer included, counted once for each answer. */
function NamedInstead({ results, name }: { results: Props["results"]; name: string }) {
  let body: ReactNode;
  const read = results === "error" ? [] : results.filter((result) => result.read);
  if (results === "error") body = <Failed what="the businesses" />;
  else if (!read.length) body = <p>Not measured yet.</p>;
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
        <p className="muted">
          Number of answers that name each business. Source: {name}’s answers below.
        </p>
      </>
    ) : (
      <p>The answers named no business.</p>
    );
  }
  return (
    <section className="card" aria-labelledby="named">
      <h2 id="named">Who {name} names</h2>
      {body}
    </section>
  );
}

function FixFirst({ readiness }: { readiness: Props["readiness"] }) {
  const report = readiness && typeof readiness === "object" ? readiness : null;
  const fixes = (report?.checks ?? [])
    .map((check) => ({ ...check, lost: check.max_points - check.points }))
    .filter((check) => check.lost >= 0.5)
    .sort((a, b) => b.lost - a.lost)
    .slice(0, 4);
  return (
    <section className="card" aria-labelledby="fix">
      <h2 id="fix">Fix first</h2>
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
          <p className="muted">
            Ordered by the readiness points that are missing. A fix makes your pages easier to find
            and quote. It does not promise that an assistant will name you.
          </p>
        </>
      )}
    </section>
  );
}

function Questions({ results, name }: { results: Props["results"]; name: string }) {
  return (
    <section className="card" aria-labelledby="questions">
      <h2 id="questions">Questions and answers</h2>
      {results === "error" ? (
        <Failed what="the answers" />
      ) : !results.length ? (
        <p>No question has been asked yet.</p>
      ) : (
        <ul className={styles.questions}>
          {results.map((result) => (
            <li key={`${result.question}-${result.engine}-${result.run_no}`}>
              <QuestionRow result={result} name={name} />
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function QuestionRow({ result, name }: { result: Result; name: string }) {
  return (
    <details>
      <summary>
        <span>
          {result.question} {result.is_branded && <span className="tag">Contains your name</span>}
        </span>
        <Outcome result={result} />
      </summary>
      {result.answer ? (
        <>
          <p className="muted">
            {name}’s answer{result.answered_at && `, ${dateTime(result.answered_at)}`}, written by
            AI
          </p>
          {/* Plain text: nothing in an answer is drawn as HTML or run. */}
          <div className={styles.answer} dir="auto">
            {result.answer}
          </div>
          <h3>Sources</h3>
          {result.sources.length ? (
            <ol className={styles.sources}>
              {result.sources.map((source) => (
                <li key={source.url}>
                  <a href={source.url} target="_blank" rel="noopener noreferrer nofollow">
                    {source.title || source.domain}
                  </a>{" "}
                  <span className="muted">{source.domain}</span>{" "}
                  {source.is_own && <span className="tag success">Your website</span>}
                </li>
              ))}
            </ol>
          ) : (
            <p className="muted">{name} gave no sources for this answer.</p>
          )}
        </>
      ) : (
        <p className="muted">
          {result.status === "failed" ? questionError(result.error_code) : "Not answered yet."}
        </p>
      )}
    </details>
  );
}

function Outcome({ result }: { result: Result }) {
  if (result.status === "failed") return <span className="tag error">No answer</span>;
  if (result.status !== "succeeded") return <span className="tag">Waiting</span>;
  if (!result.read)
    return <span className="tag warning">{result.error_code ? "Not read" : "Reading"}</span>;
  if (!result.mentioned) return <span className="tag warning">Not named</span>;
  return <span className="tag success">Named, position {result.rank}</span>;
}
