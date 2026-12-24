import Link from "next/link";
import type { ReactNode } from "react";

import { AskAgain } from "@/app/setup/ask-again";
import type { Brand, EngineScore, Result, SiteReadiness } from "@/lib/api";
import { date, dateTime, questionError, scanError } from "@/lib/words";

import styles from "./dashboard.module.css";

type Props = {
  brand: Brand;
  score: EngineScore | null | "error";
  results: Result[] | "error";
  readiness: SiteReadiness | "checking" | "error" | null;
  /** The engine shown: the one the score and answers come from. Null before any question. */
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

type Engine = { name: string; provider: string };
const ANY_ENGINE: Engine = { name: "the AI engine", provider: "the engine’s maker" };

/** Draws only what is stored. A number that is missing is named as missing (BR-42). */
export function DashboardView({
  brand,
  score,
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
  const { name, provider } = engine ?? ANY_ENGINE;
  const asOf = score !== "error" && score?.measured != null ? score.computed_at : null;
  return (
    <>
      <div className="row">
        <div>
          <h1>{title}</h1>
          <p className="muted">
            How often {name} names you, and how ready your website is
            {asOf && ` · data as of ${dateTime(asOf)}`}
          </p>
        </div>
        {actions && <div className="push">{actions}</div>}
      </div>
      {googleCards}
      <div className={styles.columns}>
        <ScoreCard brand={brand} score={score} name={name}>
          {weekly === true && "Each question is asked once a week on every engine of your plan. "}
          {weekly === false && "Free plan: your questions are asked once. "}
          {engine
            ? `The answers come from ${provider}’s official API with web search on. The ${name} app can answer differently, and each answer can change from day to day.`
            : "The answers come from the engine maker’s official API with web search on. The engine’s own app can answer differently, and each answer can change from day to day."}
        </ScoreCard>
        <div className={styles.stack}>
          <ReadinessCard brand={brand} readiness={readiness} />
          {googleChannels}
        </div>
      </div>
      <div className={styles.columns}>
        <NamedInstead results={results} name={name} />
        {changes ?? <FixFirst readiness={readiness} />}
      </div>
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

function ScoreCard({
  brand,
  score,
  name,
  children,
}: {
  brand: Brand;
  score: Props["score"];
  name: string;
  children: ReactNode;
}) {
  return (
    <section className="card" aria-labelledby="score">
      <h2 id="score">Measured Score on {name}</h2>
      <ScoreBody brand={brand} score={score} name={name} />
      <p className="note info">{children}</p>
      <hr />
      <p className="muted">
        <strong>Combined Visibility Index: not measured yet.</strong> It also needs your Google
        presence, which Kyro does not measure yet.
      </p>
    </section>
  );
}

function ScoreBody({ brand, score, name }: { brand: Brand; score: Props["score"]; name: string }) {
  if (score === "error") return <Failed what="your score" />;
  if (!score)
    return (
      <>
        <Ring value={null} />
        <p className="muted">
          Your questions have not been asked, so there is no score.{" "}
          <Link href="/setup?step=questions">Check your questions</Link>
        </p>
      </>
    );

  const { progress, measured, low, high, answers, mentions } = score;
  const done = progress.questions - progress.waiting;
  if (progress.waiting > progress.lost)
    return (
      <div role="status">
        <Ring value={null} />
        <p>
          Asking {name}: {done} of {progress.questions} questions finished.
        </p>
        <Bar share={done / progress.questions} />
        <p className="muted">This page updates by itself. You can close it and come back.</p>
      </div>
    );

  const missing = progress.lost + progress.failed + progress.unread;
  return (
    <>
      <Ring value={measured} />
      {measured != null && low != null && high != null ? (
        <>
          <p className={styles.center}>
            {name} named you in{" "}
            <strong>
              {mentions} of {answers}
            </strong>{" "}
            {answers === 1 ? "answer" : "answers"}.
          </p>
          <p className={`muted ${styles.center}`}>
            95% band {Math.round(low)}–{Math.round(high)}. With {answers}{" "}
            {answers === 1 ? "answer" : "answers"}, the real value can be anywhere in this range.
            {!score.previous && " One snapshot shows no trend."}
          </p>
          {score.previous && <Change score={score} previous={score.previous} />}
          <details>
            <summary>How this score is made</summary>
            <p className="muted">
              35% how often you are named, 25% how often your website is a source, 20% how early you
              are named, 20% the tone. These weights are a starting point and have not been tested
              against results. Model: {score.model_id}.
            </p>
          </details>
        </>
      ) : (
        <p className="muted">
          {progress.unread > 0
            ? `${progress.unread} of ${progress.answered} answers could not be read, so there is no score.`
            : "No question got a usable answer, so there is no score."}
        </p>
      )}
      {missing > 0 && (
        <>
          <p className="note">
            {missing} of {progress.questions} questions{" "}
            {missing === 1 ? "has no result" : "have no result"}.{" "}
            {questionError(progress.failure_codes[0])}
          </p>
          <AskAgain brand={brand.id} label="Ask the missing questions again" />
        </>
      )}
    </>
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
    <p className={`muted ${styles.center}`}>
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
                <a href="/improve" aria-label={`Open Improve Pages: ${check.label}`}>
                  Open
                </a>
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
