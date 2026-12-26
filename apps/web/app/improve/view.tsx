import Link from "next/link";
import { LockedButton } from "@/components/locks";
import { Tabs } from "@/components/tabs";
import { PriorityTag } from "@/components/tags";
import { Info } from "@/components/info";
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
import { changedWords, decidable, FIX_ORDER, MEASURE, rate, VERDICT } from "@/lib/improve";
import type { Lock } from "@/lib/locks";
import { VERDICT_LABELS, type Verdict } from "@/lib/results";
import { dateTime } from "@/lib/words";

import { ConfirmApplied, Decide, MakeChangeSet, PullRequest, Rewrite } from "./forms";
import styles from "./improve.module.css";
import { CopyHtml, EvidencePanel, JsonLdPanel } from "./tabs";

/** FR-4.2: each key fact of the original, and what the edit did with it. */
type KeyPoints = { kept: string[]; dropped: string[]; contradicted: string[]; blocked: number };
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
  /** They came from an Optimize button. */
  opened?: boolean;
};

export function ImproveView(props: Props) {
  const { diagnostics, tasks, task, change, fixLock, creditsLeft } = props;
  const pages = diagnostics === "error" ? [] : diagnostics.pages;
  const page = task ? pages.find((p) => p.id === task.page_id) : undefined;
  const name = page?.title || task?.title;
  return (
    <div className={styles.page}>
      <div className="row">
        <div>
          <h1>
            {name ?? "Improve Pages"}{" "}
            {name && task?.target_url && (
              <span className={styles.address}>{pathOf(task.target_url)}</span>
            )}
          </h1>
          <p className="muted">Diagnose, rewrite, check, export, measure</p>
        </div>
        <div className="push row">
          {!fixLock && typeof creditsLeft === "number" && (
            <Link className="muted" href="/settings?tab=usage">
              {creditsLeft} {creditsLeft === 1 ? "credit" : "credits"} left
            </Link>
          )}
          {change && (
            <>
              {props.github?.available && <a href="#fixed-page">Open GitHub pull request</a>}
              <a className="button primary" href="#fixed-page">
                Export
              </a>
            </>
          )}
        </div>
      </div>
      {props.opened && (
        <p className="note info" role="status">
          Opened in Improve Pages (no credits spent).
        </p>
      )}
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
            <h2 className={styles.small}>Pages to improve · {byPage(tasks).length}</h2>
            <TaskList tasks={tasks} pages={pages} current={task} />
            {diagnostics !== "error" && <Readable diagnostics={diagnostics} />}
          </div>
          {task ? (
            <Detail {...props} task={task} page={page} />
          ) : (
            <p className="muted">Choose a page to see its fix.</p>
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
              {page && (
                <span className={`tag ${i === 3 ? "" : open ? "warning" : "success"}`}>
                  {i === 3 ? "Last" : open ? `${open} open` : checks.length ? "Done" : "No check"}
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
      <Info label="How sure these are" text>
        Every suggestion is a hypothesis until it has been tested against pages you left unchanged.
        See <Link href="/results">Results</Link>.
      </Info>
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
      </span>
    </div>
  );
}

const pathOf = (url: string) => {
  try {
    return new URL(url).pathname;
  } catch {
    return url;
  }
};

const finished = (t: OptTask) => t.status === "done" || t.status === "verified";

/** One group for each page, in the order of the checked pages. A task without a page is last. */
function byPage(tasks: OptTask[], pages: Page[] = []): OptTask[][] {
  const groups = new Map<string, OptTask[]>();
  for (const task of tasks) {
    const key = task.page_id ?? task.id;
    groups.set(key, [...(groups.get(key) ?? []), task]);
  }
  const place = (group: OptTask[]) => {
    const at = pages.findIndex((page) => page.id === group[0]!.page_id);
    return at < 0 ? pages.length : at;
  };
  return [...groups.values()].sort((a, b) => place(a) - place(b));
}

function TaskList({
  tasks,
  pages,
  current,
}: {
  tasks: OptTask[];
  pages: Page[];
  current: OptTask | null;
}) {
  return (
    <ul className={styles.tasks} aria-label="Pages to improve">
      {byPage(tasks, pages).map((group) => {
        const next = group.find((t) => !finished(t)) ?? group[0]!;
        const count = (status: string) => group.filter((t) => t.status === status).length;
        const states = [
          [count("open") + count("in_progress"), "open"],
          [count("done"), "done"],
          [count("verified"), "verified"],
        ]
          .filter(([n]) => n)
          .map(([n, word]) => `${n} ${word}`);
        return (
          <li key={next.id}>
            <a
              className={styles.box}
              href={`/improve?task=${next.id}`}
              aria-current={group.some((t) => t.id === current?.id) ? "true" : undefined}
            >
              <strong>{pages.find((p) => p.id === next.page_id)?.title ?? next.title}</strong>
              <span className={styles.tags}>
                <PriorityTag priority={next.priority} />
                <span className="muted">{states.join(", ")}</span>
              </span>
            </a>
          </li>
        );
      })}
    </ul>
  );
}

function Detail(props: Props & { task: OptTask; page: Page | undefined }) {
  const { brand, tasks, task, page, job, change, fixLock, exportLock, evidence } = props;
  const edits = job?.edits ?? [];
  const main =
    edits.find((e) => e.kind !== "faq" && e.decision === "accepted") ??
    edits.find((e) => e.kind !== "faq" && e.verdict !== "rejected") ??
    edits.find((e) => e.kind !== "faq");
  const accepted = edits.filter((e) => e.decision === "accepted").length;
  const waiting = edits.filter((e) => decidable(e) && e.id !== main?.id);
  const siblings =
    tasks === "error"
      ? []
      : tasks.filter((t) => t.page_id && t.page_id === task.page_id && t.id !== task.id);
  const problems = (page?.checks ?? []).filter((c) => !c.passed).slice(0, 2);
  const lost = new Set([task, ...siblings].map((t) => t.prompt_id).filter(Boolean)).size;
  const after = main && (main.final_text ?? main.proposed);
  return (
    <section className={styles.compare} aria-label="Task detail">
      <div className={styles.panel}>
        <div className="row">
          <h3>Before</h3>
          {lost > 0 && (
            <span className="tag error push">
              {lost} lost {lost === 1 ? "prompt" : "prompts"}
            </span>
          )}
        </div>
        {main && after && (
          <p className={styles.text}>
            {main.original ? (
              <>
                “<Words text={main.original} other={after} className={styles.gone} />”
              </>
            ) : (
              "(new text)"
            )}
          </p>
        )}
        {problems.map((c) => (
          <div key={c.id} className={`note error ${styles.problem}`}>
            <strong>{c.label}</strong>
            <span>{c.detail}</span>
          </div>
        ))}
        {task.why.length > 0 && (
          <p className="muted">
            <strong>Why this task: </strong>
            {task.why.join(" ")}
          </p>
        )}
        {siblings.length > 0 && (
          <p className="muted">
            <strong>Also on this page: </strong>
            {siblings.map((t, i) => (
              <span key={t.id}>
                {i > 0 && ", "}
                <a href={`/improve?task=${t.id}`}>{t.title}</a>
              </span>
            ))}
          </p>
        )}
      </div>
      <div className={styles.panel}>
        <div className="row">
          <h3>After</h3>
          <span className={styles.priority}>
            Priority: {task.priority.charAt(0).toUpperCase() + task.priority.slice(1)}
          </span>
        </div>
        {main && after && (
          <p className={styles.text}>
            “<Words text={after} other={main.original ?? ""} className={styles.added} />”
          </p>
        )}
        {main && decidable(main) && (
          <Decide brand={brand.id} edit={main.id} flagged={main.verdict === "flagged"} />
        )}
        {edits.length > 0 && <Guard edits={edits} evidence={evidence ?? []} editable={!fixLock} />}
        {waiting.map((e) => (
          <Edit key={e.id} brand={brand.id} edit={e} />
        ))}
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
        {job?.status === "succeeded" &&
          accepted > 0 &&
          !change &&
          (exportLock ? (
            <LockedButton lock={exportLock}>Export</LockedButton>
          ) : (
            <MakeChangeSet brand={brand.id} job={job.id} />
          ))}
        {fixLock ? (
          <LockedButton lock={fixLock}>Rewrite this section · 2 credits</LockedButton>
        ) : !task.passage_id ? (
          <p className="muted">
            This task is a technical fix: no rewrite is needed and no credits are spent.
          </p>
        ) : !job || (!change && (job.status === "succeeded" || job.status === "failed")) ? (
          <Rewrite brand={brand.id} task={task.id} after={job?.id} />
        ) : null}
      </div>
    </section>
  );
}

/** Text with its changed words marked. Never drawn as HTML. */
function Words({ text, other, className }: { text: string; other: string; className?: string }) {
  if (!other) return <Marked text={text} />;
  return changedWords(text, other).map((piece, i) =>
    piece.changed ? (
      <mark key={i} className={className}>
        {piece.text}
      </mark>
    ) : (
      piece.text
    ),
  );
}

/** What the fact guard did with this rewrite: counts, key points and the evidence it used. */
function Guard({
  edits,
  evidence,
  editable,
}: {
  edits: OptEdit[];
  evidence: Fact[];
  editable: boolean;
}) {
  const count = (verdict: OptEdit["verdict"]) => edits.filter((e) => e.verdict === verdict).length;
  const points = edits.map((e) => (e.key_points ?? {}) as Partial<KeyPoints>);
  const total = (key: "kept" | "dropped" | "contradicted") =>
    points.reduce((sum, p) => sum + (p[key]?.length ?? 0), 0);
  const blocked = points.reduce((sum, p) => sum + (p.blocked ?? 0), 0);
  const kept = total("kept");
  const all = kept + total("dropped") + total("contradicted");
  const used = new Set(edits.flatMap((e) => e.evidence_refs));
  const sources = [...new Set(evidence.filter((f) => used.has(f.id) && f.url).map((f) => f.url!))];
  const notes = edits.filter((e) => e.reason || e.stale);
  return (
    <>
      <p className={styles.tags}>
        <span className="tag success">{count("accepted")} accepted</span>
        {count("placeholder") > 0 && (
          <span className="tag warning">{count("placeholder")} need a fact</span>
        )}
        <span className="tag warning">{count("flagged")} flagged</span>
        <span className="tag error">{count("rejected")} rejected</span>
      </p>
      {all > 0 && (
        <p className={styles.points}>
          Key points kept: {kept} of {all} · contradictions: {total("contradicted")} · unsupported
          numbers blocked: {blocked}
        </p>
      )}
      <p className="muted">
        {blocked > 0 &&
          `Fact guard replaced ${blocked === 1 ? "an unsupported number" : `${blocked} unsupported numbers`}. `}
        {sources.length > 0 && `Evidence: ${sources.map(pathOf).join(", ")}. `}
        {editable && <a href="#about-page">Add fact</a>}
      </p>
      {notes.length > 0 && (
        <details>
          <summary>Why some edits were held back</summary>
          <ul className={styles.list}>
            {notes.map((e) => (
              <li key={e.id} className="muted">
                <span className={VERDICT[e.verdict].tag}>{VERDICT[e.verdict].label}</span>{" "}
                {e.stale ? "The page changed: rewrite again." : e.reason}
              </li>
            ))}
          </ul>
        </details>
      )}
    </>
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
    <div className="card" id="about-page">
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
        <thead className="hidden-text">
          <tr>
            <th scope="col">Check</th>
            <th scope="col">Result</th>
          </tr>
        </thead>
        <tbody>
          {page.checks.map((c) => (
            <tr key={c.id}>
              <td title={c.detail}>
                {c.label} {c.tier > 1 && <span className="tag">Tier {c.tier}</span>}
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
    <section id="fixed-page" aria-label="Fixed page" className={`card ${styles.fixed}`}>
      <div className={styles.head}>
        <h2>Fixed page</h2>
        <span className="muted">Ready to place on your site. Kyro never publishes it for you.</span>
      </div>
      <div className={styles.compare}>
        <div className={styles.panel} role="region" aria-label="Preview of the fixed section">
          <span className="muted">Preview of the fixed section</span>
          <div>
            {change.blocks
              .flatMap((block) => block.after.split("\n\n"))
              .map((paragraph, i) => (
                <p key={i} style={{ whiteSpace: "pre-line" }}>
                  {/^#+ /.test(paragraph) ? (
                    <strong>{paragraph.replace(/^#+ /, "")}</strong>
                  ) : (
                    <Marked text={paragraph} />
                  )}
                </p>
              ))}
          </div>
        </div>
        <div className={styles.placing}>
          <h3>Where to place it</h3>
          <p className="muted">On {change.url ? pathOf(change.url) : "your page"}:</p>
          <ul className="muted">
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
          <div className="row">
            <CopyHtml brand={brand} change={change.id} html={change.html} />
            <a className="button" href={href("html")}>
              Download HTML
            </a>
            <a className="button" href={href("txt")}>
              Text
            </a>
            <a className="button" href={href("docx")}>
              Word
            </a>
          </div>
          {github?.connected && github.repository && (
            <PullRequest brand={brand} change={change.id} />
          )}
          {github && github.available && !github.connected && (
            <p className="muted">
              Site in GitHub? <Link href="/settings?tab=connections">Connect GitHub</Link> to get a
              pull request instead.
            </p>
          )}
        </div>
      </div>
      {change.exported_at && (
        <p className="muted">
          Exported {dateTime(change.exported_at)}
          {change.export_kind === "pull_request" ? " as a pull request" : ""}.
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
      <Info label="What this shows" text>
        This is an observation after you published, not proof of cause.{" "}
        <Link href="/results">Results</Link> compares it with pages you left unchanged.
      </Info>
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
