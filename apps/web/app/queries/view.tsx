import Link from "next/link";

import { LockedButton, LockNote } from "@/components/locks";
import { Tabs } from "@/components/tabs";
import { Heading, Info } from "@/components/info";
import type { AccuracyClaim, Brand, QuestionList, Result, SpotCheck } from "@/lib/api";
import type { Lock } from "@/lib/locks";
import { type Row, rows, summary } from "@/lib/queries";
import { dateTime } from "@/lib/words";

import { NewQuery, PinButton, SpotCheckButton } from "./buttons";
import styles from "./queries.module.css";
import { OpenRow } from "./row";

const NAMES: Record<string, string> = {
  chatgpt: "ChatGPT",
  gemini: "Gemini",
  perplexity: "Perplexity",
  claude: "Claude",
};
const name = (engine: string) => NAMES[engine] ?? engine;
const list = (items: string[]) =>
  items.length > 1 ? `${items.slice(0, -1).join(", ")} and ${items.at(-1)}` : (items[0] ?? "");

type Props = {
  brand: Brand;
  results: Result[] | "error";
  questions: QuestionList | "error";
  checks: SpotCheck[] | "error";
  claims: AccuracyClaim[] | "error";
  engines: string[];
  engine: string | null;
  lock: Lock | null;
  left: number | null;
  idempotencyKey: string;
};

export function QueriesView(props: Props) {
  const { brand, results, questions, engines, engine, lock } = props;
  return (
    <div className={styles.page}>
      <div className="row">
        <div>
          <h1>AI Queries</h1>
          <p className="muted">
            See how {list(engines.map(name)) || "AI assistants"}{" "}
            {engines.length === 1 ? "answers" : "answer"} questions about{" "}
            {brand.category?.toLowerCase() ?? "your business"}
            {brand.city && ` in ${brand.city}`}
          </p>
        </div>
        {lock ? (
          <div className="push row">
            <LockedButton lock={lock}>Spot-check pinned</LockedButton>
            <LockedButton lock={lock}>+ Test new query</LockedButton>
          </div>
        ) : (
          <>
            {questions !== "error" && (
              <SpotCheckButton
                brand={brand.id}
                prompts={questions.questions
                  .filter((q) => q.pinned && q.status === "active")
                  .slice(0, 5)
                  .map((q) => q.id)}
                left={props.left}
                idempotencyKey={props.idempotencyKey}
              />
            )}
            {results !== "error" && results.length > 0 && (
              <NewQuery
                brand={brand.id}
                engines={engines.length}
                left={props.left}
                idempotencyKey={`${props.idempotencyKey}-new`}
              />
            )}
          </>
        )}
      </div>
      {lock && (
        <LockNote lock={lock}>
          This is your one-time snapshot. Weekly tracking, pins and spot-checks start on{" "}
          {lock.name ?? "a paid plan"}.
        </LockNote>
      )}
      {results !== "error" && questions !== "error" && results.length > 0 && (
        <Rate {...props} results={results} questions={questions} />
      )}
      <section className="card">
        <Tabs
          label="AI Queries"
          tabs={[
            {
              id: "results",
              label: "Prompts & results",
              panel:
                results === "error" || questions === "error" ? (
                  <p className="note error" role="alert">
                    Your questions could not be loaded. Try again in a minute.
                  </p>
                ) : (
                  <Table {...props} results={results} questions={questions} />
                ),
            },
            {
              id: "accuracy",
              label: "Accuracy Check",
              panel: <Accuracy claims={props.claims} />,
            },
          ]}
        />
      </section>
      <SpotChecks checks={props.checks} engine={engine} />
    </div>
  );
}

type Loaded = Props & { results: Result[]; questions: QuestionList };

function Rate({ results, questions, engine }: Loaded) {
  const total = summary(rows(results, questions.questions, engine));
  const counted = results.filter((r) => engine === null || r.engine === engine);
  const asked = counted.length;
  const questionsAsked = new Set(counted.map((r) => r.prompt_id)).size;
  const enginesAsked = new Set(counted.map((r) => r.engine)).size;
  return (
    <section className="card" aria-labelledby="rate">
      {total ? (
        <>
          <div className="row">
            <Heading
              id="rate"
              about="how this is counted"
              title={`AI answers named you for ${Math.round((total.k / total.n) * 100)}% of your questions`}
            >
              <p>
                Based on {total.n} tracked questions in the past 7 days (
                {engine ? name(engine) : "all engines"}); a question counts when an engine named you
                in the first run of the week. Wilson 95% band: {Math.round(total.low)}%–
                {Math.round(total.high)}%. Plan limit {questions.limit} questions.
              </p>
              <p>
                <strong>{asked} probes this week:</strong> {questionsAsked} questions ×{" "}
                {enginesAsked} {enginesAsked === 1 ? "engine" : "engines"}
                {asked > questionsAsked * enginesAsked &&
                  `, plus ${asked - questionsAsked * enginesAsked} re-runs for answers that flipped or sat between 20% and 80%`}
                . Included, no credits. Asked through the engine makers’ official APIs: the apps can
                answer differently.
              </p>
            </Heading>
            <strong className={`push ${styles.count}`}>
              {total.k} of {total.n} questions
            </strong>
          </div>
          <div className={`bar ${styles.rate}`} aria-hidden="true">
            <span style={{ width: `${(total.k / total.n) * 100}%` }} />
          </div>
        </>
      ) : (
        <h2 id="rate">Waiting for the first answers</h2>
      )}
      {total && (
        <p className="muted">
          95% band {Math.round(total.low)}%–{Math.round(total.high)}% · {asked} probes this week
        </p>
      )}
    </section>
  );
}

function Table({ brand, results, questions, engines, engine, lock }: Loaded) {
  if (!results.length) {
    return (
      <>
        <h2>{brand.results_hidden ? "Hidden on your plan" : "Not measured yet"}</h2>
        <p className="muted">
          {brand.results_hidden
            ? "These answers are older than the history your plan shows."
            : "Answers appear here once your questions have been asked."}{" "}
          <Link href="/dashboard">Go to the dashboard</Link>
        </p>
      </>
    );
  }
  return (
    <>
      <nav aria-label="Engine" className={styles.engines}>
        {[null, ...engines].map((e) => (
          <Link
            key={e ?? "all"}
            href={e ? `/queries?engine=${e}` : "/queries"}
            className="button pill"
            aria-current={e === engine ? "page" : undefined}
          >
            {e ? name(e) : "All"}
          </Link>
        ))}
      </nav>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Question</th>
              <th scope="col">Funnel</th>
              <th scope="col">Mentioned</th>
              <th scope="col">Who appeared instead</th>
              <th scope="col">Impact</th>
              <th scope="col">
                <span className="hidden-text">Pin</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {rows(results, questions.questions, engine).map((row) => (
              <OpenRow
                key={row.id}
                question={row.question}
                cells={<Cells row={row} brand={brand.id} locked={lock !== null} />}
                answers={<Answers answers={row.answers} />}
              />
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

const capital = (word: string) => word.charAt(0).toUpperCase() + word.slice(1);

function Named({ named }: { named: boolean }) {
  return (
    <span className={`tag ${named ? "success" : "error"}`}>
      <span aria-hidden="true">{named ? "✓ " : "✕ "}</span>
      {named ? "Yes" : "No"}
    </span>
  );
}

function Cells({ row, brand, locked }: { row: Row; brand: string; locked: boolean }) {
  return (
    <>
      <td>
        {row.funnel ? <span className="tag">{capital(row.funnel)}</span> : "–"}
        {row.branded && <div className="muted">Names your business: excluded from comparisons</div>}
      </td>
      <td>
        {row.countsFrom ? (
          <span className="muted">New, not in score yet</span>
        ) : row.failed ? (
          <span className="tag warning">Could not ask</span>
        ) : row.mentioned === null ? (
          <span className="muted">Waiting</span>
        ) : (
          <>
            <Named named={row.mentioned} />
            <div className="muted">
              {row.namedBy} of {row.read} {row.read === 1 ? "engine" : "engines"}
              {row.rerun && " · re-run"}
            </div>
          </>
        )}
      </td>
      <td>
        {row.instead.length === 0
          ? "—"
          : row.instead.map((i, n) => (
              <span key={i.name}>
                {n > 0 && ", "}
                {i.name} <span className="muted">({i.kind})</span>
              </span>
            ))}
      </td>
      <td>{row.impact ?? "–"}</td>
      <td>
        {!locked && (
          <PinButton brand={brand} prompt={row.id} pinned={row.pinned} question={row.question} />
        )}
      </td>
    </>
  );
}

function Answers({ answers }: { answers: Result[] }) {
  const done = answers.filter((a) => a.answer);
  if (!done.length) return <p className="muted">No answer stored yet.</p>;
  return done.map((a) => (
    <div key={`${a.engine}-${a.run_no}`} className={styles.answer}>
      <p>
        <strong>{name(a.engine)}</strong>
        <span className="muted">
          {a.run_no > 1 && " · re-run, not counted"}
          {a.answered_at && ` · ${dateTime(a.answered_at)}`}
          {a.model_id && ` · ${a.model_id}`}
          {a.rank && ` · named at position ${a.rank}`}
          {a.sentiment && ` · ${a.sentiment}`}
        </span>
      </p>
      <p className={styles.text}>{a.answer}</p>
      {a.sources.length > 0 && (
        <p className="muted">
          Sources:{" "}
          {a.sources.map((s, n) => (
            <span key={s.url}>
              {n > 0 && ", "}
              <a href={s.url} target="_blank" rel="noopener noreferrer nofollow">
                {s.domain}
              </a>
              {s.is_own && " (your site)"}
            </span>
          ))}
        </p>
      )}
    </div>
  ));
}

function SpotChecks({ checks, engine }: { checks: SpotCheck[] | "error"; engine: string | null }) {
  if (checks === "error") {
    return (
      <p className="note error" role="alert">
        Spot-checks could not be loaded.
      </p>
    );
  }
  const latest = checks[0];
  if (!latest) return null;
  const shown = latest.results.filter((r) => engine === null || r.engine === engine);
  return (
    <section className="card" aria-labelledby="spot">
      <h2 id="spot">Latest spot-check</h2>
      <p className="muted">
        Asked {dateTime(latest.created_at)} on {list(latest.engines.map(name))}. Not part of the
        weekly score.
      </p>
      <ul className={styles.list}>
        {shown.map((r) => (
          <li key={`${r.prompt_id}-${r.engine}`} className={styles.item}>
            <div className={styles.main}>
              <details>
                <summary>
                  {r.question} <span className="muted">· {name(r.engine)}</span>
                </summary>
                <Answers answers={[r]} />
              </details>
            </div>
            <div className={styles.cell}>
              {r.status === "failed" ? (
                <span className="tag warning">Could not ask</span>
              ) : r.mentioned === null ? (
                <span className="muted">Waiting</span>
              ) : (
                <Named named={r.mentioned} />
              )}
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}

const VERDICT = {
  contradicted: { label: "Contradicted", tag: "tag error" },
  unverifiable: { label: "Unverifiable", tag: "tag warning" },
  supported: { label: "Supported", tag: "tag success" },
} as const;

/** FR-2.13: what the answers state about the business, judged against its own pages. */
function Accuracy({ claims }: { claims: AccuracyClaim[] | "error" }) {
  return (
    <section aria-label="Accuracy Check">
      {claims === "error" ? (
        <p className="note error" role="alert">
          The claims could not be loaded.
        </p>
      ) : claims.length === 0 ? (
        <p className="muted">
          No claims yet. They are read from answers that name you, after each answer comes in.
        </p>
      ) : (
        <>
          <p className="row">
            {(["contradicted", "unverifiable", "supported"] as const).map((v) => (
              <span key={v} className={VERDICT[v].tag}>
                {claims.filter((c) => c.verdict === v).length} {VERDICT[v].label.toLowerCase()}
              </span>
            ))}
            <span className="muted">
              {claims.filter((c) => c.verdict !== null).length} of {claims.length} claims checked
              against your crawled pages
            </span>
          </p>
          <Info label="How good the checker is" text>
            Checker quality: not yet measured. Precision and recall appear here once the 50-claim
            labelled test set is scored.
          </Info>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  <th scope="col">Claim in AI answer</th>
                  <th scope="col">Verdict</th>
                  <th scope="col">Evidence</th>
                  <th scope="col">
                    <span className="hidden-text">Action</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {claims.map((c) => (
                  <tr key={c.id}>
                    <td title={`${c.question} · ${name(c.engine)}`}>{c.claim}</td>
                    <td>
                      {c.verdict ? (
                        <span className={VERDICT[c.verdict].tag}>{VERDICT[c.verdict].label}</span>
                      ) : (
                        <span className="muted">Not checked yet: within the weekly limit</span>
                      )}
                    </td>
                    <td>
                      {c.evidence_quote ? (
                        <>
                          “{c.evidence_quote}”{" "}
                          {c.evidence_url && (
                            <a href={c.evidence_url} target="_blank" rel="noopener noreferrer">
                              {new URL(c.evidence_url).pathname}
                            </a>
                          )}
                        </>
                      ) : (
                        c.verdict === "unverifiable" && "Your pages do not say."
                      )}
                    </td>
                    <td>
                      {c.verdict === "contradicted" && <Link href="/improve">Fix page</Link>}
                      {c.verdict === "unverifiable" && <Link href="/improve">Add fact</Link>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="muted">Automated judgments, limited per plan.</p>
        </>
      )}
    </section>
  );
}
