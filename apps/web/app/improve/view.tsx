import { LockedButton } from "@/components/locks";
import type {
  Brand,
  ChangeMeasure,
  ChangeSet,
  Diagnostics,
  GitHubStatus,
  OptJob,
  OptTask,
  PageStructure,
} from "@/lib/api";
import { decidable, FIX_ORDER, MEASURE, rate, VERDICT } from "@/lib/improve";
import type { Lock } from "@/lib/locks";
import { VERDICT_LABELS, type Verdict } from "@/lib/results";
import { dateTime } from "@/lib/words";

import { ConfirmApplied, Copied, Decide, MakeChangeSet, PullRequest, Rewrite } from "./forms";
import styles from "./improve.module.css";

const PRIORITY: Record<OptTask["priority"], string> = {
  high: "tag error",
  medium: "tag warning",
  low: "tag",
};
const STATUS: Record<OptTask["status"], string> = {
  open: "Open",
  in_progress: "In progress",
  done: "Done",
  verified: "Verified",
};

type Props = {
  brand: Brand;
  diagnostics: Diagnostics | "error";
  tasks: OptTask[] | "error";
  task: OptTask | null;
  job: OptJob | null;
  change: ChangeSet | null;
  measure: ChangeMeasure | null;
  github: GitHubStatus | null;
  fixLock: Lock | null;
  exportLock: Lock | null;
  structure?: PageStructure | null;
};

export function ImproveView(props: Props) {
  const { diagnostics, tasks, task } = props;
  return (
    <main className={styles.page}>
      <div>
        <h1>Improve Pages</h1>
        <p className="muted">
          Diagnose, rewrite, check, export, measure. Kyro never publishes for you.
        </p>
      </div>
      <div className={styles.columns}>
        <aside className={styles.side}>
          <section className="card" aria-label="Fix order">
            <h2>Fix order</h2>
            <ol className={styles.order}>
              {FIX_ORDER.map(([name, detail]) => (
                <li key={name}>
                  <strong>{name}</strong>
                  <span className="muted"> · {detail}</span>
                </li>
              ))}
            </ol>
            <p className="muted">
              Every suggestion is a hypothesis until it is compared with pages you left unchanged.
            </p>
          </section>
          <Pages diagnostics={diagnostics} />
        </aside>
        <div className={styles.main}>
          {tasks === "error" ? (
            <p className="note error" role="alert">
              Tasks could not be loaded. Try again in a minute.
            </p>
          ) : tasks.length === 0 ? (
            <section className="card">
              <h2>No tasks yet</h2>
              <p className="muted">
                Tasks appear after a scan and your first weekly answers. Open a lost question in AI
                Queries to start one.
              </p>
            </section>
          ) : (
            <>
              <TaskList tasks={tasks} current={task?.id ?? null} />
              {task && <Detail {...props} task={task} />}
            </>
          )}
        </div>
      </div>
    </main>
  );
}

function Pages({ diagnostics }: { diagnostics: Diagnostics | "error" }) {
  if (diagnostics === "error")
    return (
      <p className="note error" role="alert">
        The diagnosis could not be loaded.
      </p>
    );
  return (
    <section className="card" aria-label="Pages to improve">
      <h2>Pages to improve · {diagnostics.pages.filter((p) => p.open_tasks).length}</h2>
      {diagnostics.pages.length === 0 ? (
        <p className="muted">Not diagnosed yet. Pages appear after your site is scanned.</p>
      ) : (
        <>
          <ul className={styles.list}>
            {diagnostics.pages
              .filter((p) => p.open_tasks)
              .map((p) => (
                <li key={p.id} className="row">
                  <span>{p.title || p.url}</span>
                  {p.priority && (
                    <span className={`${PRIORITY[p.priority]} push`}>{p.priority}</span>
                  )}
                  <span className="muted">{p.open_tasks} open</span>
                </li>
              ))}
          </ul>
          <p className="muted">
            Pages the crawler could read: {diagnostics.pages_read} of {diagnostics.pages.length}
            {diagnostics.data_as_of && ` · data as of ${dateTime(diagnostics.data_as_of)}`}
          </p>
        </>
      )}
    </section>
  );
}

function TaskList({ tasks, current }: { tasks: OptTask[]; current: string | null }) {
  return (
    <section className="card" aria-label="Tasks">
      <h2>Tasks</h2>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Task</th>
              <th scope="col">Priority</th>
              <th scope="col">Status</th>
            </tr>
          </thead>
          <tbody>
            {tasks.map((t) => (
              <tr key={t.id}>
                <td>
                  <a
                    href={`/improve?task=${t.id}`}
                    aria-current={t.id === current ? "true" : undefined}
                  >
                    {t.title}
                  </a>
                  {t.target_url && <div className="muted">{t.target_url}</div>}
                </td>
                <td>
                  <span className={PRIORITY[t.priority]}>{t.priority}</span>
                </td>
                <td>{STATUS[t.status]}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function Detail({
  brand,
  task,
  job,
  change,
  measure,
  github,
  fixLock,
  exportLock,
  structure,
}: Props & { task: OptTask }) {
  const edits = job?.edits ?? [];
  const accepted = edits.filter((e) => e.decision === "accepted").length;
  return (
    <section className="card" aria-label="Task detail">
      <h2>{task.title}</h2>
      {task.why.length > 0 && (
        <p>
          <strong>Why this task: </strong>
          {task.why.join(" ")}
        </p>
      )}
      {fixLock ? (
        <LockedButton lock={fixLock}>Rewrite this section · 2 credits</LockedButton>
      ) : !task.passage_id ? (
        <p className="muted">
          This task is a technical fix: no rewrite is needed and no credits are spent.
        </p>
      ) : !job || job.status === "succeeded" || job.status === "failed" ? (
        <Rewrite brand={brand.id} task={task.id} after={job?.id} />
      ) : null}
      {job && (job.status === "queued" || job.status === "running") && (
        <p role="status">
          Writing and checking the rewrite… 2 credits are held, charged only if it is delivered.
        </p>
      )}
      {job?.status === "failed" && (
        <p className="note error" role="alert">
          The rewrite failed ({job.error_code ?? "error"}). Your credits were released.
        </p>
      )}
      {edits.map((e) => (
        <article key={e.id} className={styles.edit} aria-label="Proposed edit">
          <div className="row">
            <span className={VERDICT[e.verdict].tag}>{VERDICT[e.verdict].label}</span>
            {e.stale && <span className="tag warning">Page changed: rewrite again</span>}
            {e.decision && (
              <span className="tag push">
                {e.decision === "accepted" ? "You accepted" : "You rejected"}
              </span>
            )}
          </div>
          {e.kind === "faq" ? (
            <div>
              <p className="muted">
                FAQ{e.answers ? ` · answers the lost question “${e.answers}”` : ""}
              </p>
              <p>
                <strong>{e.question}</strong>
              </p>
              <p>{e.final_text ?? e.proposed}</p>
            </div>
          ) : (
            <div className={styles.compare}>
              <div>
                <p className="muted">Before</p>
                <p>{e.original || "(new text)"}</p>
              </div>
              <div>
                <p className="muted">After</p>
                <p>{e.final_text ?? e.proposed}</p>
              </div>
            </div>
          )}
          {e.reason && <p className="muted">{e.reason}</p>}
          {decidable(e) && (
            <Decide brand={brand.id} edit={e.id} flagged={e.verdict === "flagged"} />
          )}
        </article>
      ))}
      {job?.status === "succeeded" &&
        accepted > 0 &&
        !change &&
        (exportLock ? (
          <LockedButton lock={exportLock}>Export</LockedButton>
        ) : (
          <MakeChangeSet brand={brand.id} job={job.id} />
        ))}
      {change && <Export brand={brand.id} change={change} github={github} />}
      {structure && <Headings structure={structure} />}
      {measure && change && (
        <Measure brand={brand.id} change={change.id} measure={measure} task={task} />
      )}
    </section>
  );
}

function Export({
  brand,
  change,
  github,
}: {
  brand: string;
  change: ChangeSet;
  github: GitHubStatus | null;
}) {
  const href = (format: string) =>
    `/improve/export?brand=${brand}&change=${change.id}&format=${format}`;
  return (
    <section aria-label="Fixed page" className={styles.block}>
      <h3>Fixed page</h3>
      <p className="muted">Ready to place on your site. Kyro never publishes it for you.</p>
      <div className="row">
        <a className="button" href={href("html")}>
          Download HTML
        </a>
        <a className="button" href={href("txt")}>
          Download text
        </a>
        <a className="button" href={href("docx")}>
          Download Word
        </a>
      </div>
      {change.exported_at ? (
        <p className="muted">
          Exported {dateTime(change.exported_at)}
          {change.export_kind === "pull_request" ? " as a pull request" : ""}.
        </p>
      ) : (
        <Copied brand={brand} change={change.id} />
      )}
      {github?.connected && github.repository && <PullRequest brand={brand} change={change.id} />}
      {github && github.available && !github.connected && (
        <p className="muted">
          Site in GitHub? <a href="/settings?tab=connections">Connect GitHub</a> to get a pull
          request instead.
        </p>
      )}
    </section>
  );
}

function Measure({
  brand,
  change,
  measure,
  task,
}: {
  brand: string;
  change: string;
  measure: ChangeMeasure;
  task: OptTask;
}) {
  const gsc = measure.search_console;
  return (
    <section aria-label="Measure" className={styles.block}>
      <h3>Measure</h3>
      <p>
        <strong>{MEASURE[measure.state]}</strong>
      </p>
      <p className="muted">{measure.note}</p>
      {measure.detected_live_at && (
        <>
          <p>Live since {dateTime(measure.detected_live_at)}.</p>
          {(task.status === "open" || task.status === "in_progress") && (
            <ConfirmApplied brand={brand} change={change} />
          )}
        </>
      )}
      <dl className={styles.facts}>
        <dt>Mentioned before</dt>
        <dd>{rate(measure.before)}</dd>
        <dt>Mentioned after</dt>
        <dd>{rate(measure.after)}</dd>
      </dl>
      {gsc.connected ? (
        gsc.clicks_after !== null && gsc.clicks_after !== undefined ? (
          <p>
            Search Console for this page: {gsc.clicks_before} clicks and {gsc.impressions_before}{" "}
            impressions in the {gsc.days_before} days before; {gsc.clicks_after} clicks and{" "}
            {gsc.impressions_after} impressions in the {gsc.days_after} days after
            {gsc.data_as_of && ` · data as of ${gsc.data_as_of}`}.
          </p>
        ) : (
          <p className="muted">
            Search Console figures appear once the change is live and new days are imported.
          </p>
        )
      ) : (
        <p className="muted">
          <a href="/settings?tab=connections">Connect Search Console</a> to see this page’s clicks
          and impressions before and after.
        </p>
      )}
      {measure.verdict && (
        <p>
          Results, week of {measure.verdict_week}:{" "}
          <strong>{VERDICT_LABELS[measure.verdict as Verdict] ?? measure.verdict}</strong>
        </p>
      )}
      <p className="muted">
        This is an observation after you published, not proof of cause.{" "}
        <a href="/results">Results</a> compares it with pages you left unchanged.
      </p>
    </section>
  );
}

/** FR-4.4: from stored data only; the owner copies what they want. */
function Headings({ structure }: { structure: PageStructure }) {
  return (
    <section aria-label="Headings" className={styles.block}>
      <h3>Headings and entity line</h3>
      <p>
        <span className="muted">Entity line: </span>
        {structure.entity}
      </p>
      {structure.notes.map((note) => (
        <p key={note} className="muted">
          {note}
        </p>
      ))}
      <ul className={styles.list}>
        {structure.outline.map((h) => (
          <li key={`${h.level}-${h.text}`}>
            <span className="tag">H{h.level}</span> {h.text}
            <div className="muted">{h.reason}</div>
          </li>
        ))}
      </ul>
      <p className="muted">
        Suggestions from your stored page and profile. Copy what fits; Kyro never publishes it.
      </p>
    </section>
  );
}
