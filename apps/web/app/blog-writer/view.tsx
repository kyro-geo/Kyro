import Link from "next/link";
import { LockedButton, LockNote } from "@/components/locks";
import { ListTable } from "@/components/list-table";
import { PRIORITY_ORDER, PriorityTag, StatusTag } from "@/components/tags";
import type {
  ArticleChecks,
  ArticleDraft,
  ArticleJob,
  ArticleObservation,
  BlogBrief,
  BlogTopics,
  Brand,
  GitHubStatus,
} from "@/lib/api";
import { FORMATS, LANGUAGES, OBSERVED, VERDICTS } from "@/lib/blog";
import type { Lock } from "@/lib/locks";
import { dateTime } from "@/lib/words";

import styles from "./blog.module.css";
import {
  ConfirmPublished,
  Copy,
  Discard,
  Editor,
  Generate,
  LiveUrl,
  PullRequest,
  Restore,
  WriteOwn,
} from "./forms";

type Props = {
  brand: Brand;
  topics: BlogTopics | "error";
  topicId: string | null;
  brief: BlogBrief | null;
  job: ArticleJob | null;
  draft: ArticleDraft | null;
  checks: ArticleChecks | null;
  observed: ArticleObservation | null;
  github: GitHubStatus | null;
  lock: Lock | null;
  exportLock: Lock | null;
  pullLock: Lock | null;
  notice: string | null;
};

const NOTICES: Record<string, string> = {
  refunded: "Draft discarded. Its credits came back.",
  discarded: "Draft discarded.",
};
const percent = (value: number | null | undefined) =>
  value === null || value === undefined ? "Not measured" : `${Math.round(value * 100)}%`;

/** S-9 Blog Writer: topics, brief, editor, output and what was observed after publishing. */
export function BlogView(props: Props) {
  const { brand, topics, lock, notice } = props;
  return (
    <div className={styles.page}>
      <div>
        <h1>Blog Writer</h1>
        <p className="muted">
          Articles for the questions where AI assistants name others. Kyro drafts; you publish.
        </p>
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
      {props.draft ? (
        <DraftArea {...props} draft={props.draft} />
      ) : props.brief ? (
        <BriefCard brand={brand.id} brief={props.brief} />
      ) : null}
      {props.observed && props.draft && (
        <Observed brand={brand.id} draft={props.draft} observed={props.observed} />
      )}
      {!props.draft && <TopicTable topics={topics} current={props.topicId} />}
      {!lock && !props.draft && !props.brief && (
        <section className="card" aria-labelledby="own-title">
          <h2 id="own-title">Write my own</h2>
          <p className="muted">
            Your own article on any topic, with the same free checks. Kyro does not rewrite it.
          </p>
          <WriteOwn brand={brand.id} task="" topic="" prompts={[]} />
        </section>
      )}
    </div>
  );
}

function TopicTable({ topics, current }: { topics: BlogTopics | "error"; current: string | null }) {
  return (
    <section className="card" aria-labelledby="topics-title">
      <h2 id="topics-title">
        Topics <span className="muted">From questions where competitors are named</span>
      </h2>
      {topics === "error" ? (
        <p className="note error" role="alert">
          We could not load your topics. Reload the page to try again.
        </p>
      ) : topics.topics.length === 0 ? (
        <p className="muted">
          No topics yet. Topics come from the questions where competitors are named and you are not:
          open <Link href="/competitors#gaps">topic gaps</Link> and choose Optimize.
        </p>
      ) : (
        <>
          <ListTable
            noun="topics"
            sorts={[
              { key: "title", label: "Topic, A to Z" },
              { key: "priority", label: "Priority, high first" },
              { key: "competitors", label: "Most competitors", descending: true },
            ]}
            rows={topics.topics.map((topic) => ({
              id: topic.task_id,
              text: `${topic.topic} ${topic.competitors.join(" ")}`,
              status: topic.status,
              sort: {
                title: topic.topic,
                priority: PRIORITY_ORDER[topic.priority] ?? 3,
                competitors: topic.competitors.length,
              },
              row: (
                <tr key={topic.task_id}>
                  <td>
                    <a
                      href={`/blog-writer?topic=${topic.task_id}`}
                      aria-current={topic.task_id === current ? "true" : undefined}
                    >
                      {topic.topic}
                    </a>
                    {topic.why[0] && <p className="muted">{topic.why[0]}</p>}
                  </td>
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
                      href={`/blog-writer?topic=${topic.task_id}`}
                      aria-label={`Open: ${topic.topic}`}
                    >
                      Open
                    </a>
                  </td>
                </tr>
              ),
            }))}
          >
            <thead>
              <tr>
                <th scope="col">Topic</th>
                <th scope="col">Competitors seen</th>
                <th scope="col">Priority</th>
                <th scope="col">Status</th>
                <th scope="col">Action</th>
              </tr>
            </thead>
          </ListTable>
          <p className="muted">
            Source: your stored AI answers. Data as of{" "}
            {topics.data_as_of ? dateTime(topics.data_as_of) : "not measured yet"}.
          </p>
        </>
      )}
    </section>
  );
}

function BriefCard({ brand, brief }: { brand: string; brief: BlogBrief }) {
  const chosen = brief.prompts.filter((p) => p.selected).map((p) => p.id);
  return (
    <section className="card" aria-labelledby="brief-title">
      <h2 id="brief-title">{brief.topic}</h2>
      <ul className={styles.list}>
        {brief.why.map((line) => (
          <li key={line}>{line}</li>
        ))}
      </ul>
      {brief.existing_page && (
        <p className="note info">
          Your page <a href={brief.existing_page.url}>{brief.existing_page.title}</a> already covers
          this ({brief.existing_page.coverage}). Refreshing it may beat a new article.
        </p>
      )}
      <Generate brand={brand} task={brief.task_id} credits={brief.costs.article}>
        <fieldset className={styles.prompts}>
          <legend>Target questions (measured before and after you publish)</legend>
          {brief.prompts.map((prompt) => (
            <label key={prompt.id} className={styles.check}>
              <input
                type="checkbox"
                name="prompt"
                value={prompt.id}
                defaultChecked={prompt.selected}
              />
              {prompt.text}
              {prompt.lost && <span className="tag warning">Competitor named</span>}
            </label>
          ))}
        </fieldset>
        <label htmlFor="brief-format">Format</label>
        <select id="brief-format" name="format" defaultValue={brief.formats[0]}>
          {brief.formats.map((f) => (
            <option key={f} value={f}>
              {FORMATS[f] ?? f}
            </option>
          ))}
        </select>
        <label htmlFor="brief-language">Language</label>
        <select id="brief-language" name="language" defaultValue="en">
          {brief.languages.map((l) => (
            <option key={l} value={l}>
              {LANGUAGES[l] ?? l}
            </option>
          ))}
        </select>
        <label htmlFor="brief-city">City (optional)</label>
        <input id="brief-city" name="city" defaultValue={brief.city ?? ""} maxLength={100} />
        <label htmlFor="brief-facts">Facts first: one per line, up to 5 (saved as yours)</label>
        <textarea id="brief-facts" name="facts" rows={4} maxLength={2000} />
        <p className="muted">
          {brief.facts} verified facts on file. Numbers, quotes and names without a source become
          [ADD VERIFIED STAT] for you to fill.
        </p>
        <label className={styles.check}>
          <input type="checkbox" name="external" /> Also use cited external sources (shown with
          their links)
        </label>
        {brief.existing_page && (
          <label className={styles.check}>
            <input type="checkbox" name="refresh" value="yes" /> Refresh my existing page instead (
            {brief.costs.article_refresh} credits)
          </label>
        )}
        <p className="muted">Credits are charged only when the article is delivered.</p>
      </Generate>
      <WriteOwn brand={brand} task={brief.task_id} topic={brief.topic} prompts={chosen} />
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

function DraftArea(props: Props & { draft: ArticleDraft }) {
  const { brand, draft, checks, github, pullLock, exportLock } = props;
  const side = [
    { id: "evidence", label: "Evidence", node: <Evidence draft={draft} checks={checks} /> },
    { id: "schema", label: "Schema", node: <SchemaPanel checks={checks} /> },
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
          {!checks?.related_pages.length && <li className="muted">No related pages found.</li>}
        </ul>
      ),
    },
    {
      id: "checks",
      label: "Checks",
      node: (
        <ul className={styles.list}>
          {checks?.state === "not_run" && <li className="muted">Write something to run them.</li>}
          {(checks?.checks ?? []).map((check) => (
            <li key={check.id}>
              <span className={check.passed ? "tag success" : "tag warning"}>
                {check.passed ? "Pass" : "To do"}
              </span>{" "}
              {check.label}
            </li>
          ))}
        </ul>
      ),
    },
    {
      id: "versions",
      label: "Versions",
      node: (
        <ul className={styles.list}>
          {draft.versions.map((v) => (
            <li key={v.version} className="row">
              <span>
                {v.version}. {v.label} · {dateTime(v.created_at)}
              </span>
              {v.version !== draft.version && (
                <Restore brand={brand.id} draft={draft.id} version={v.version} />
              )}
            </li>
          ))}
        </ul>
      ),
    },
  ];
  return (
    <>
      <p className="muted">
        <a href="/blog-writer">All topics</a> · {draft.topic} · {LANGUAGES[draft.language]} ·{" "}
        {draft.mode === "own" ? "Written by you" : "Written with AI"}
      </p>
      {draft.evidence_changed && (
        <p className="note">Some facts this draft used changed since. Check the Evidence tab.</p>
      )}
      {checks && checks.state !== "not_run" && <FactGuard checks={checks} />}
      <Editor key={`${draft.id}-${draft.version}`} brand={brand.id} draft={draft} side={side} />
      <section className="card" aria-labelledby="output-title">
        <h2 id="output-title">Use it</h2>
        <p className="muted">
          Kyro never publishes. Copy or download it, then publish on your site. We look for it after
          every crawl.
        </p>
        {exportLock ? (
          <LockedButton lock={exportLock}>Copy and download</LockedButton>
        ) : (
          <>
            <Copy brand={brand.id} draft={draft.id} />
            <p className="row">
              Download:
              {(["md", "html", "txt", "docx"] as const).map((format) => (
                <a
                  key={format}
                  className="button"
                  href={`/blog-writer/export?brand=${brand.id}&draft=${draft.id}&format=${format}`}
                >
                  {format === "md" ? "Markdown" : format.toUpperCase()}
                </a>
              ))}
            </p>
          </>
        )}
        {pullLock ? (
          <LockedButton lock={pullLock}>Pull request</LockedButton>
        ) : github?.connected && github.repository ? (
          <PullRequest brand={brand.id} draft={draft.id} />
        ) : github?.available ? (
          <p className="muted">
            Site in GitHub? <Link href="/settings?tab=connections">Connect GitHub</Link> to get a
            pull request with the article file.
          </p>
        ) : null}
        {draft.exported_at && (
          <p className="muted">First exported {dateTime(draft.exported_at)}.</p>
        )}
        <Discard brand={brand.id} draft={draft.id} written={draft.mode !== "own"} />
      </section>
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

function Evidence({ draft, checks }: { draft: ArticleDraft; checks: ArticleChecks | null }) {
  if (!checks || checks.state === "not_run")
    return <p className="muted">The checks run once the article has text.</p>;
  return (
    <>
      <p className="muted">
        {checks.words} words · {checks.placeholders} placeholders · {checks.unsupported} passages to
        check. {draft.mode === "own" ? "Your text is never rewritten." : ""}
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
        <h2 id="observed-title">After you publish</h2>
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
      <p className="muted">
        Source: Kyro&apos;s weekly answers from the engines&apos; APIs for the target questions,
        which can differ from the consumer apps. A pasted address counts from the day you paste it.
      </p>
    </section>
  );
}
