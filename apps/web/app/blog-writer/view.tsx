import Link from "next/link";
import { LockedButton, LockNote } from "@/components/locks";
import { ListTable } from "@/components/list-table";
import { PriorityTag, StatusTag } from "@/components/tags";
import type {
  ArticleChecks,
  ArticleDraft,
  ArticleJob,
  ArticleObservation,
  BlogBrief,
  BlogTopics,
  Brand,
  Fact,
  GitHubStatus,
} from "@/lib/api";
import { OBSERVED, VERDICTS } from "@/lib/blog";
import type { Lock } from "@/lib/locks";
import { dateTime } from "@/lib/words";

import { Heading } from "@/components/info";

import styles from "./blog.module.css";
import { CreateArticle } from "./create";
import { CheckList, type Panel } from "./editor";
import { ConfirmPublished, Discard, LiveUrl, Restore } from "./forms";

/** The latest draft's fact-guard figures, when the API sends them. */
type Guard = { kept: number; facts: number; unsupported: number; placeholders: number };
type Topics = BlogTopics & { last_guard?: Guard };
type Props = {
  brand: Brand;
  topics: Topics | "error";
  credits?: { left: number; article: number; metadata: number } | null;
  topicId: string | null;
  brief: BlogBrief | null;
  job: ArticleJob | null;
  draft: ArticleDraft | null;
  checks: ArticleChecks | null;
  observed: ArticleObservation | null;
  github: GitHubStatus | null;
  /** What the article may use. */
  facts?: Fact[] | null;
  /** What happened at GitHub, after "Connect GitHub". */
  connection?: string | null;
  lock: Lock | null;
  exportLock: Lock | null;
  pullLock: Lock | null;
  notice: string | null;
};

const NOTICES: Record<string, string> = {
  opened: "Opened in Blog Writer (no credits spent).",
  refunded: "Draft discarded. Its credits came back.",
  discarded: "Draft discarded.",
};
const percent = (value: number | null | undefined) =>
  value === null || value === undefined ? "Not measured" : `${Math.round(value * 100)}%`;

/** S-9 Blog Writer: topics, brief, editor, output and what was observed after publishing. */
export function BlogView(props: Props) {
  const { brand, topics, lock, notice, credits } = props;
  return (
    <div className={styles.page}>
      {credits && !lock && (
        <p className="note info">
          {credits.left} credits left this month · article {credits.article} · metadata{" "}
          {credits.metadata}
        </p>
      )}
      <div>
        <h1>Blog Writer</h1>
        <p className="muted">Articles for topics where competitors appear and you don’t</p>
      </div>
      {notice && NOTICES[notice] && (
        <p className="note info" role="status">
          {NOTICES[notice]}
        </p>
      )}
      {lock && (
        <LockNote lock={lock}>
          Your plan shows the topics only. Writing, the editor and exports need a paid plan.
        </LockNote>
      )}
      {props.job && <JobCard job={props.job} />}
      {props.connection && (
        <p className="note info" role="status">
          {props.connection}
        </p>
      )}
      {props.draft && props.checks && props.checks.state !== "not_run" ? (
        <FactGuard checks={props.checks} />
      ) : (
        <GuardCard last={topics === "error" ? undefined : topics.last_guard} />
      )}
      <TopicTable topics={topics} current={props.topicId ?? props.draft?.task_id ?? null} />
      {!lock && (
        <CreateArticle
          brand={brand.id}
          city={brand.city}
          brief={props.brief}
          topics={
            topics === "error"
              ? []
              : topics.topics.map((t) => ({ id: t.task_id, topic: t.topic, source: t.source }))
          }
          github={props.github}
          draft={props.draft}
          facts={props.facts ?? null}
          panels={panelsOf(props)}
          canExport={!props.exportLock}
          exportNote={
            props.exportLock && (
              <LockedButton lock={props.exportLock}>Copy and download</LockedButton>
            )
          }
          pullNote={
            props.pullLock && <LockedButton lock={props.pullLock}>Pull request</LockedButton>
          }
          costs={{ article: credits?.article ?? 0, metadata: credits?.metadata ?? 0 }}
          after={props.draft && <After {...props} draft={props.draft} />}
        />
      )}
    </div>
  );
}

/** What every draft goes through (BR-25), with the latest draft's own figures when there are any. */
function GuardCard({ last }: { last?: Guard }) {
  return (
    <section className="card" aria-labelledby="guard-title">
      <Heading id="guard-title" title="Fact-guard result on every draft">
        The article opens with a two-sentence answer, then the detail. You review, copy and publish
        it yourself. Kyro never publishes for you.
      </Heading>
      <p className="row">
        {last ? (
          <>
            <span className="tag">
              Facts kept: {last.kept} of {last.facts}
            </span>
            <span className="tag">Unsupported numbers: {last.unsupported}</span>
            <span className="tag">
              {last.placeholders} {last.placeholders === 1 ? "placeholder" : "placeholders"} left:
              [ADD VERIFIED STAT]
            </span>
          </>
        ) : (
          <>
            <span className="tag">Facts are kept or the edit is rejected</span>
            <span className="tag">Unsupported numbers are replaced</span>
            <span className="tag">Gaps show as [ADD VERIFIED STAT]</span>
          </>
        )}
      </p>
    </section>
  );
}

const SOURCE: Record<string, string> = {
  prompt: "Lost prompt",
  topic: "Competitor page",
  keyword: "Keyword (not ranking)",
  fix_first: "Fix first",
  user: "Your topic",
};

function TopicTable({ topics, current }: { topics: Topics | "error"; current: string | null }) {
  const heading = (
    <h2 id="topics-title">
      Topics <span className="muted">From lost prompts, keywords and competitor pages</span>
    </h2>
  );
  return (
    <section className="card" aria-labelledby="topics-title">
      {topics === "error" ? (
        <>
          {heading}
          <p className="note error" role="alert">
            We could not load your topics. Reload the page to try again.
          </p>
        </>
      ) : topics.topics.length === 0 ? (
        <>
          {heading}
          <p className="muted">
            No topics yet. Topics come from the questions where competitors are named and you are
            not: open <Link href="/competitors#gaps">topic gaps</Link> and choose Optimize.
          </p>
        </>
      ) : (
        <ListTable
          noun="topics"
          heading={heading}
          rows={topics.topics.map((topic) => {
            const action = topic.status === "open" ? "Generate" : "Open";
            return {
              id: topic.task_id,
              text: `${topic.topic} ${topic.competitors.join(" ")} ${SOURCE[topic.source] ?? ""}`,
              status: topic.status,
              sort: {},
              row: (
                <tr
                  key={topic.task_id}
                  aria-current={topic.task_id === current ? "true" : undefined}
                >
                  <td title={topic.why[0]}>
                    <strong>{topic.topic}</strong>
                  </td>
                  <td>{SOURCE[topic.source] ?? topic.source}</td>
                  <td>{topic.competitors.join(", ") || "None"}</td>
                  <td>
                    <PriorityTag priority={topic.priority} />
                  </td>
                  <td>
                    <StatusTag status={topic.status} />
                  </td>
                  <td>
                    <a
                      className="button"
                      href={`/blog-writer?topic=${topic.task_id}#create`}
                      aria-label={`${action}: ${topic.topic}`}
                    >
                      {action}
                    </a>
                  </td>
                </tr>
              ),
            };
          })}
        >
          <thead>
            <tr>
              <th scope="col">Topic</th>
              <th scope="col">Source</th>
              <th scope="col">Competitors covering it</th>
              <th scope="col">Priority</th>
              <th scope="col">Status</th>
              <th scope="col">Action</th>
            </tr>
          </thead>
        </ListTable>
      )}
    </section>
  );
}

function JobCard({ job }: { job: ArticleJob }) {
  if (job.status === "queued" || job.status === "running")
    return (
      <p className="note info" role="status">
        Kyro is writing your article. It usually takes a few minutes; this page updates by itself.
      </p>
    );
  if (job.status === "failed")
    return (
      <p className="note error" role="alert">
        The article could not be written ({job.error_code ?? "error"}).{" "}
        {job.credit_state === "released" ? "Your credits were released." : ""} You can try again.
      </p>
    );
  return null;
}

/** The free results under the editor. They come back with the page after every save. */
function panelsOf({ brand, draft, checks }: Props): Panel[] {
  const waiting = <p className="muted">They run once the article has text.</p>;
  const run = checks && checks.state !== "not_run" ? checks : null;
  return [
    { id: "schema", label: "Schema", node: run ? <SchemaPanel checks={run} /> : waiting },
    {
      id: "links",
      label: "Links",
      node: (
        <ul className={styles.list}>
          {(checks?.related_pages ?? []).map((page) => (
            <li key={page.url}>
              <a href={page.url}>{page.title}</a>
            </li>
          ))}
          {!checks?.related_pages.length && <li className="muted">No related pages found yet.</li>}
        </ul>
      ),
    },
    {
      id: "checks",
      label: "Checks",
      node: run ? (
        <>
          <CheckList checks={run.checks} />
          <Passages own={draft?.mode === "own"} checks={run} />
          <p className="muted">These run again, free, after every edit.</p>
        </>
      ) : (
        waiting
      ),
    },
    {
      id: "versions",
      label: "Version history",
      node: draft ? (
        <ul className={styles.list}>
          {draft.versions.map((v) => (
            <li key={v.version} className="row">
              <span>
                <strong>v{v.version}</strong> {v.label} · {dateTime(v.created_at)}
              </span>
              {v.version !== draft.version && (
                <Restore brand={brand.id} draft={draft.id} version={v.version} />
              )}
            </li>
          ))}
        </ul>
      ) : (
        <p className="muted">Versions appear once you start writing.</p>
      ),
    },
  ];
}

function After({ brand, draft, observed }: Props & { draft: ArticleDraft }) {
  return (
    <>
      {draft.evidence_changed && (
        <p className="note">Some facts this draft used changed since. Read it again.</p>
      )}
      {observed && <Observed brand={brand.id} draft={draft} observed={observed} />}
      <details className={styles.panel}>
        <summary>Discard this draft</summary>
        <Discard brand={brand.id} draft={draft.id} written={draft.mode !== "own"} />
      </details>
    </>
  );
}

/** What the fact guard found in this version (BR-25). */
function FactGuard({ checks }: { checks: ArticleChecks }) {
  return (
    <section className="card" aria-labelledby="guard-title">
      <h2 id="guard-title">Fact-guard result on this draft</h2>
      <p className="row">
        <span className={`tag ${checks.unsupported ? "warning" : "success"}`}>
          Passages to check: {checks.unsupported}
        </span>
        <span className={`tag ${checks.placeholders ? "warning" : "success"}`}>
          Placeholders left: {checks.placeholders}
        </span>
      </p>
      <p className="muted">You review, copy and publish it yourself. Kyro never publishes it.</p>
    </section>
  );
}

function Passages({ own, checks }: { own: boolean; checks: ArticleChecks }) {
  return (
    <>
      <p className="muted">
        {checks.words} words · {checks.placeholders} placeholders · {checks.unsupported} passages to
        check. {own ? "Your text is never rewritten." : ""}
      </p>
      <ul className={styles.list}>
        {checks.passages.map((passage, i) => {
          const verdict = VERDICTS[passage.verdict] ?? { label: passage.verdict, tag: "tag" };
          return (
            <li key={i}>
              <span className={verdict.tag}>{verdict.label}</span> <strong>{passage.where}</strong>
              <p className="muted">{passage.text}</p>
              {passage.reasons.map((reason) => (
                <p key={reason} className="muted">
                  {reason}
                </p>
              ))}
            </li>
          );
        })}
      </ul>
    </>
  );
}

function SchemaPanel({ checks }: { checks: ArticleChecks | null }) {
  const blocks = checks?.schema_blocks ?? [];
  if (!blocks.length) return <p className="muted">No structured data yet.</p>;
  return (
    <>
      {blocks.map((block) => (
        <div key={block.type}>
          <p>
            <strong>{block.type}</strong>{" "}
            <span className={block.valid ? "tag success" : "tag warning"}>
              {block.valid ? "Valid" : "Fix first"}
            </span>
          </p>
          {block.problems.map((problem) => (
            <p key={problem} className="muted">
              {problem}
            </p>
          ))}
          <pre className={styles.json}>{block.json_ld}</pre>
        </div>
      ))}
      <p className="muted">Paste it into the page&apos;s head. Kyro never runs it.</p>
    </>
  );
}

function Observed({
  brand,
  draft,
  observed,
}: {
  brand: string;
  draft: ArticleDraft;
  observed: ArticleObservation;
}) {
  return (
    <section className="card" aria-labelledby="observed-title">
      <div className="row">
        <Heading id="observed-title" title="Verification">
          Source: Kyro&apos;s weekly answers from the engines&apos; APIs for the target questions,
          which can differ from the consumer apps. A pasted address counts from the day you paste
          it.
        </Heading>
        <span className={observed.state === "higher_after" ? "tag success push" : "tag push"}>
          {OBSERVED[observed.state] ?? observed.state}
        </span>
      </div>
      {draft.live_url ? (
        <p>
          Found at <a href={draft.live_url}>{draft.live_url}</a>
          {draft.detected_at ? ` on ${dateTime(draft.detected_at)}` : ""}.
        </p>
      ) : (
        <LiveUrl brand={brand} draft={draft.id} />
      )}
      {draft.detected_at && !draft.confirmed_at && (
        <ConfirmPublished brand={brand} draft={draft.id} />
      )}
      <p>{observed.note}</p>
      {observed.detected_at && (
        <dl className={styles.list}>
          <div>
            <dt>Before ({observed.before.weeks} weeks)</dt>
            <dd>
              {percent(observed.before.rate)} of {observed.before.answers} answers (95% band{" "}
              {percent(observed.before.low)} to {percent(observed.before.high)})
            </dd>
          </div>
          <div>
            <dt>After ({observed.after.weeks} weeks)</dt>
            <dd>
              {percent(observed.after.rate)} of {observed.after.answers} answers (95% band{" "}
              {percent(observed.after.low)} to {percent(observed.after.high)})
            </dd>
          </div>
        </dl>
      )}
    </section>
  );
}
