import Link from "next/link";
import { LockedButton } from "@/components/locks";
import { Tabs } from "@/components/tabs";
import { PriorityTag, StatusTag } from "@/components/tags";
import type {
  Brand,
  ChangeMeasure,
  ChangeSet,
  Diagnostics,
  Fact,
  GitHubStatus,
  OptEdit,
  OptJob,
  OptTask,
  PageStructure,
} from "@/lib/api";
import { decidable, FIX_ORDER, MEASURE, rate, VERDICT } from "@/lib/improve";
import type { Lock } from "@/lib/locks";
import { VERDICT_LABELS, type Verdict } from "@/lib/results";
import { dateTime } from "@/lib/words";

import { ConfirmApplied, Decide, MakeChangeSet, PullRequest, Rewrite } from "./forms";
import styles from "./improve.module.css";
import { CopyHtml, EvidencePanel, JsonLdPanel } from "./tabs";

type Page = Diagnostics["pages"][number];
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
  evidence?: Fact[] | null;
  creditsLeft?: number | null;
};

export function ImproveView(props: Props) {
  const { diagnostics, tasks, task, change, fixLock, creditsLeft } = props;
  const pages = diagnostics === "error" ? [] : diagnostics.pages;
  const page = task ? pages.find((p) => p.id === task.page_id) : undefined;
  return (
    <div className={styles.page}>
      <div className={styles.head}>
        <div>
          <h1>Improve Pages</h1>
          <p className="muted">
            Diagnose, rewrite, check, export, measure. Kyro never publishes for you.
          </p>
        </div>
        {!fixLock && typeof creditsLeft === "number" && (
          <Link className="push" href="/settings?tab=usage">
            {creditsLeft} {creditsLeft === 1 ? "credit" : "credits"} left
          </Link>
        )}
      </div>
      <FixOrder page={page} />
      {diagnostics === "error" && (
        <p className="note error" role="alert">
          The diagnosis could not be loaded.
        </p>
      )}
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
          {diagnostics !== "error" && <Readable diagnostics={diagnostics} />}
        </section>
      ) : (
        <section className={`card ${styles.columns}`} aria-label="Pages to improve">
          <div className={styles.side}>
            <h2>
              Tasks <span className="tag">{tasks.length}</span>
            </h2>
            <TaskList tasks={tasks} current={task?.id ?? null} />
            {diagnostics !== "error" && <Readable diagnostics={diagnostics} />}
          </div>
          {task ? (
            <Detail {...props} task={task} />
          ) : (
            <p className="muted">Choose a task to see its fix.</p>
          )}
        </section>
      )}
      {change && <Export brand={props.brand.id} change={change} github={props.github} />}
      {task && <Tabbed {...props} task={task} page={page} />}
    </div>
  );
}

/** BR-43. With a page chosen, each step also says how many of its checks are open. */
function FixOrder({ page }: { page: Page | undefined }) {
  return (
    <section className="card" aria-label="Fix order">
      <div className={styles.head}>
        <h2>Fix order{page && " for this page"}</h2>
        <span className="muted">Highest-evidence changes first</span>
      </div>
      <ol className={`cols-4 ${styles.order}`}>
        {FIX_ORDER.map(([name, detail], i) => {
          const checks = page?.checks.filter((c) => c.tier === i + 1) ?? [];
          const open = checks.filter((c) => !c.passed).length;
          return (
            <li key={name}>
              {checks.length > 0 && (
                <span className={`tag ${open ? "warning" : "success"}`}>
                  {open ? `${open} open` : "Passed"}
                </span>
              )}
              <strong>
                {i + 1}. {name}
              </strong>
              <span className="muted">{detail}</span>
            </li>
          );
        })}
      </ol>
      <p className="muted">
        Every suggestion is a hypothesis until it is compared with pages you left unchanged. See{" "}
        <Link href="/results">Results</Link>.
      </p>
    </section>
  );
}

function Readable({ diagnostics }: { diagnostics: Diagnostics }) {
  return (
    <div className={styles.box}>
      <strong>Pages the crawler could read</strong>
      <span className="muted">
        {diagnostics.pages.length === 0
          ? "Not diagnosed yet. Pages appear after your site is scanned."
          : `${diagnostics.pages_read} of ${diagnostics.pages.length} pages`}
        {diagnostics.data_as_of && ` · data as of ${dateTime(diagnostics.data_as_of)}`}
      </span>
    </div>
  );
}

function TaskList({ tasks, current }: { tasks: OptTask[]; current: string | null }) {
  return (
    <ul className={styles.tasks} aria-label="Tasks">
      {tasks.map((t) => (
        <li key={t.id}>
          <a
            className={styles.box}
            href={`/improve?task=${t.id}`}
            aria-current={t.id === current ? "true" : undefined}
          >
            <strong>{t.title}</strong>
            {t.target_url && <span className="muted">{t.target_url}</span>}
            <span className={styles.tags}>
              <PriorityTag priority={t.priority} />
              <StatusTag status={t.status} />
            </span>
          </a>
        </li>
      ))}
    </ul>
  );
}

function Detail({ brand, task, job, change, fixLock, exportLock }: Props & { task: OptTask }) {
  const edits = job?.edits ?? [];
  const accepted = edits.filter((e) => e.decision === "accepted").length;
  return (
    <section className={styles.main} aria-label="Task detail">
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
        <Edit key={e.id} brand={brand.id} edit={e} />
      ))}
      {job?.status === "succeeded" &&
        accepted > 0 &&
        !change &&
        (exportLock ? (
          <LockedButton lock={exportLock}>Export</LockedButton>
        ) : (
          <MakeChangeSet brand={brand.id} job={job.id} />
        ))}
    </section>
  );
}

function Edit({ brand, edit: e }: { brand: string; edit: OptEdit }) {
  return (
    <article className={styles.edit} aria-label="Proposed edit">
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
        <div className={styles.panel}>
          <h3>FAQ</h3>
          {e.answers && <p className="muted">answers the lost question “{e.answers}”</p>}
          <div className={styles.text}>
            <p>
              <strong>{e.question}</strong>
            </p>
            <p>{e.final_text ?? e.proposed}</p>
          </div>
        </div>
      ) : (
        <div className={styles.compare}>
          <div className={styles.panel}>
            <h3>Before</h3>
            <p className={styles.text}>{e.original || "(new text)"}</p>
          </div>
          <div className={styles.panel}>
            <h3>After</h3>
            <p className={styles.text}>{e.final_text ?? e.proposed}</p>
          </div>
        </div>
      )}
      {e.reason && <p className="muted">{e.reason}</p>}
      {decidable(e) && <Decide brand={brand} edit={e.id} flagged={e.verdict === "flagged"} />}
    </article>
  );
}

function Tabbed({
  brand,
  task,
  change,
  measure,
  structure,
  page,
  job,
  evidence,
  fixLock,
}: Props & { task: OptTask; page: Page | undefined }) {
  const faqs = (job?.edits ?? []).filter((e) => e.kind === "faq" && e.verdict !== "rejected");
  const tabs = [
    page && { id: "diagnostics", label: "Diagnostics", panel: <Checks page={page} /> },
    faqs.length > 0 && { id: "faqs", label: `FAQs (${faqs.length})`, panel: <Faqs faqs={faqs} /> },
    structure && {
      id: "headings",
      label: "Headings",
      panel: <Headings structure={structure} />,
    },
    task.page_id && {
      id: "jsonld",
      label: "JSON-LD",
      panel: fixLock ? (
        <LockedButton lock={fixLock}>Build JSON-LD</LockedButton>
      ) : (
        <JsonLdPanel
          key={task.id}
          brand={brand.id}
          page={task.page_id}
          faqs={faqs.filter((e) => e.decision === "accepted")}
        />
      ),
    },
    evidence && {
      id: "evidence",
      label: "Evidence",
      panel: <EvidencePanel brand={brand.id} facts={evidence} editable={!fixLock} />,
    },
    measure &&
      change && {
        id: "measure",
        label: "Measure",
        panel: <Measure brand={brand.id} change={change.id} measure={measure} task={task} />,
      },
  ].filter((t) => !!t);
  if (!tabs.length) return null;
  return (
    <div className="card">
      <Tabs label="About this page" tabs={tabs} />
    </div>
  );
}

function Faqs({ faqs }: { faqs: OptEdit[] }) {
  return (
    <section aria-label="FAQs">
      {faqs.map((e) => (
        <div key={e.id}>
          <strong>{e.question}</strong> {e.decision && <span className="tag">{e.decision}</span>}
          {e.answers && <p className="muted">Answers the lost question: “{e.answers}”</p>}
          <p>
            <Marked text={e.final_text ?? e.proposed} />
          </p>
        </div>
      ))}
      <p className="muted">Accept or reject each one above, where the edits are.</p>
    </section>
  );
}

const PLACEHOLDER = /(\[ADD [A-Z ]+\])/;

/** Text only: generated text is never put in the page as HTML. Places to fill are marked. */
function Marked({ text }: { text: string }) {
  return text.split(PLACEHOLDER).map((part, i) =>
    i % 2 ? (
      <mark key={i} className={styles.placeholder}>
        {part}
      </mark>
    ) : (
      part
    ),
  );
}

function Checks({ page }: { page: Page }) {
  return (
    <section aria-label="Diagnostics">
      <p>
        <span className="tag success">Free</span>{" "}
        <span className="muted">Diagnostics cost no credits.</span>
      </p>
      <table>
        <thead>
          <tr>
            <th scope="col">Check</th>
            <th scope="col">Result</th>
          </tr>
        </thead>
        <tbody>
          {page.checks.map((c) => (
            <tr key={c.id}>
              <td>
                {c.label} <span className="tag">Tier {c.tier}</span>
                <div className="muted">{c.detail}</div>
              </td>
              <td>
                <span className={`tag ${c.passed ? "success" : c.blocking ? "error" : "warning"}`}>
                  {c.passed ? "Pass" : c.blocking ? "Blocking" : "Flag"}
                </span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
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
    <section aria-label="Fixed page" className={`card ${styles.fixed}`}>
      <div className={styles.head}>
        <h2>Fixed page</h2>
        <span className="muted">Ready to place on your site. Kyro never publishes it for you.</span>
      </div>
      <div className={styles.compare}>
        <div className={styles.panel} role="region" aria-label="Preview of the fixed section">
          <h3>Preview of the fixed section</h3>
          <div className={styles.text}>
            {change.blocks
              .flatMap((block) => block.after.split("\n\n"))
              .map((paragraph, i) => (
                <p key={i} style={{ whiteSpace: "pre-line" }}>
                  <Marked text={paragraph} />
                </p>
              ))}
          </div>
        </div>
        <div className={styles.panel}>
          <h3>Where to place it</h3>
          <p>On {change.url || "your page"}:</p>
          <ul>
            {change.blocks.map((block, i) => (
              <li key={i}>
                {block.before
                  ? `Replace the passage that starts with “${start(block.before)}”`
                  : "Add this as a new passage."}
              </li>
            ))}
          </ul>
          {change.blocks.some((block) => PLACEHOLDER.test(block.after)) && (
            <p className="note">
              Fill the marked places first. Kyro has no evidence for them, so it left them open.
            </p>
          )}
        </div>
      </div>
      <CopyHtml brand={brand} change={change.id} html={change.html} />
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
      {change.exported_at && (
        <p className="muted">
          Exported {dateTime(change.exported_at)}
          {change.export_kind === "pull_request" ? " as a pull request" : ""}.
        </p>
      )}
      {github?.connected && github.repository && <PullRequest brand={brand} change={change.id} />}
      {github && github.available && !github.connected && (
        <p className="muted">
          Site in GitHub? <Link href="/settings?tab=connections">Connect GitHub</Link> to get a pull
          request instead.
        </p>
      )}
    </section>
  );
}

const start = (text: string) => (text.length > 80 ? `${text.slice(0, 80).trimEnd()}…` : text);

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
    <section aria-label="Measure">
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
          <Link href="/settings?tab=connections">Connect Search Console</Link> to see this page’s
          clicks and impressions before and after.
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
        <Link href="/results">Results</Link> compares it with pages you left unchanged.
      </p>
    </section>
  );
}

/** FR-4.4: from stored data only; the owner copies what they want. */
function Headings({ structure }: { structure: PageStructure }) {
  return (
    <section aria-label="Headings">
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
