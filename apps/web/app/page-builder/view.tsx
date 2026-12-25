import { LockedButton } from "@/components/locks";
import { ListTable } from "@/components/list-table";
import { PRIORITY_ORDER, PriorityTag, StatusTag } from "@/components/tags";
import type {
  Brand,
  PageBatch,
  PagePatterns,
  PagePreview,
  PagesJob,
  PageTemplate,
  PatternObservation,
} from "@/lib/api";
import type { Lock } from "@/lib/locks";
import { dateTime } from "@/lib/words";

import { ConfirmApplied, CreateTemplate, DataForm, GenerateForm, TemplateForm } from "./forms";
import styles from "./page-builder.module.css";

type Props = {
  brand: Brand;
  patterns: PagePatterns | "error";
  lock: Lock | null;
  exportLock: Lock | null;
  template: PageTemplate | null;
  batch: PageBatch | null;
  job: PagesJob | null;
  preview: PagePreview | null;
  observed: PatternObservation | null;
};

const VALIDATION: Record<string, string> = {
  ok: "tag success",
  rejected: "tag error",
  duplicate: "tag warning",
};
const FLAGS: Record<string, string> = {
  similar: "Too similar to another page",
  low_unique_share: "Low unique share",
  few_facts: "Too few unique facts",
};
const SLUG: Record<string, string> = {
  collision: "Two pages would take this address",
  exists: "Your site already has this address",
};
const OBSERVED: Record<string, string> = {
  not_live: "Not found on your site yet",
  waiting: "Too early",
  no_visible_change: "No visible change yet",
  higher_after: "Mentioned more often after you published",
  lower_after: "Mentioned less often after you published",
};
const JOB: Record<string, string> = {
  pages_not_delivered:
    "No page passed the fact check, so nothing was charged. Add more real facts to the rows.",
  spend_cap_reached: "Kyro's daily spending limit was reached. Nothing was charged; try later.",
  writer_unavailable: "Writing is not available right now. Nothing was charged.",
  queue_unavailable: "Writing could not start. Nothing was charged; try again.",
  abandoned: "Writing stopped before it finished. Nothing was charged; try again.",
};
const percent = (value: number | null | undefined) =>
  value === null || value === undefined ? "Not measured" : `${Math.round(value * 100)}%`;

/** S-10 Page Builder: patterns, template, rows, checks, estimate, preview, download, verify. */
export function PageBuilderView(props: Props) {
  const { brand, patterns, lock, template, batch } = props;
  return (
    <div className={styles.page}>
      <div>
        <h1>Page Builder: service and area pages</h1>
        <p className="muted">Batches of real, different pages from one template.</p>
      </div>
      <p className="note">
        Publishing many near-identical pages can harm your whole site in search. Kyro builds pages
        only from real, different facts that you supply, flags pages that look thin, and never
        publishes anything. Check every page before you publish it.
      </p>
      <section className="card" aria-labelledby="before-title">
        <h2 id="before-title">Check before you publish</h2>
        <p className="row">
          <span className="tag">Thin-page check on every page, free</span>
          <span className="tag">Numbers only from your facts</span>
          <span className="tag">Each page needs real, different facts from you</span>
        </p>
      </section>
      <Patterns brand={brand} patterns={patterns} lock={lock} />
      {template && !lock && <TemplateSteps {...props} template={template} />}
      {batch && template && !lock && <BatchSteps {...props} template={template} batch={batch} />}
    </div>
  );
}

function Patterns({
  brand,
  patterns,
  lock,
}: {
  brand: Brand;
  patterns: PagePatterns | "error";
  lock: Lock | null;
}) {
  if (patterns === "error")
    return (
      <p className="note error" role="alert">
        We could not load the patterns. Reload the page to try again.
      </p>
    );
  return (
    <section className="card" aria-labelledby="patterns-title">
      <h2 id="patterns-title">Patterns</h2>
      <p className="muted">
        Repeating questions you track that suit a set of pages. Source: your tracked questions
        {patterns.data_as_of ? ` · data as of ${dateTime(patterns.data_as_of)}` : ""}.
      </p>
      {patterns.patterns.length === 0 ? (
        <p>
          No pattern yet. A pattern needs three or more tracked questions that differ only in a
          place, a service or an audience.
        </p>
      ) : (
        <ListTable
          noun="patterns"
          sorts={[
            { key: "title", label: "Pattern, A to Z" },
            { key: "priority", label: "Priority, high first" },
            { key: "questions", label: "Most questions", descending: true },
          ]}
          rows={patterns.patterns.map((p) => ({
            id: p.key,
            text: `${p.name} ${p.example}`,
            status: p.status,
            sort: {
              title: p.name,
              priority: PRIORITY_ORDER[p.priority] ?? 3,
              questions: p.prompts.length,
            },
            row: (
              <tr key={p.key}>
                <td>
                  <strong>{p.name}</strong>
                  {p.existing_pages > 0 && (
                    <div className="muted">
                      Your site already has {p.existing_pages} page(s) for this. Improve them first.
                    </div>
                  )}
                </td>
                <td>{p.prompts.length}</td>
                <td>{p.example}</td>
                <td>
                  <span title={p.why.join(" ")}>
                    <PriorityTag priority={p.priority} />
                  </span>
                </td>
                <td>
                  <StatusTag status={p.status} />
                </td>
                <td>
                  {p.template_id ? (
                    <a className="button" href={`/page-builder?template=${p.template_id}`}>
                      Open template
                    </a>
                  ) : lock ? (
                    <LockedButton lock={lock}>Create template</LockedButton>
                  ) : (
                    <CreateTemplate brand={brand.id} pattern={p.key} />
                  )}
                </td>
              </tr>
            ),
          }))}
        >
          <thead>
            <tr>
              <th scope="col">Pattern</th>
              <th scope="col">Matching questions</th>
              <th scope="col">Example</th>
              <th scope="col">Priority</th>
              <th scope="col">Status</th>
              <th scope="col">Action</th>
            </tr>
          </thead>
        </ListTable>
      )}
      {patterns.single_location && patterns.patterns.length > 0 && (
        <p className="muted">
          You have no location pattern. A few strong pages beat many thin ones.
        </p>
      )}
    </section>
  );
}

function TemplateSteps({ brand, template }: Props & { template: PageTemplate }) {
  return (
    <>
      <section className={`card ${styles.step}`} aria-labelledby="template-title">
        <h2 id="template-title">1 Template: {template.pattern}</h2>
        <p className="muted">
          Fixed text stays the same on every page. Parts like {"{{ city }}"} change per page.
          Replace every [DESCRIBE …] with your own words before you publish.
        </p>
        <TemplateForm brand={brand.id} template={template} />
      </section>
      <section className={`card ${styles.step}`} aria-labelledby="data-title">
        <h2 id="data-title">2 Data</h2>
        <p className="muted">
          One row per page. Each row needs real facts that differ from the other rows, separated by
          semicolons.
          {template.location && " Put yes in serves_place only for places you really serve."} Rows
          without unique data are rejected before any credit is used.
        </p>
        <DataForm brand={brand.id} template={template} />
      </section>
    </>
  );
}

function BatchSteps(props: Props & { template: PageTemplate; batch: PageBatch }) {
  const { brand, template, batch, job, preview, observed, exportLock } = props;
  const estimate = batch.estimate;
  const writing = batch.status === "generating" || batch.status === "checking";
  return (
    <>
      <section className={`card ${styles.step}`} aria-labelledby="rows-title">
        <h2 id="rows-title">Rows</h2>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th scope="col">Row</th>
                <th scope="col">Values</th>
                <th scope="col">Facts</th>
                <th scope="col">Result</th>
              </tr>
            </thead>
            <tbody>
              {batch.rows.map((row) => (
                <tr key={row.position}>
                  <td>{row.position}</td>
                  <td>{Object.values(row.values).join(", ")}</td>
                  <td>{row.facts.join("; ") || "None"}</td>
                  <td>
                    <span className={VALIDATION[row.validation]}>
                      {row.validation === "ok" ? "OK" : row.validation}
                    </span>{" "}
                    {row.reason}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <section className={`card ${styles.step}`} aria-labelledby="estimate-title">
        <h2 id="estimate-title">3 Estimate and confirm</h2>
        <p>
          {estimate.pages} valid rows × {estimate.credits_per_page} credits = {estimate.credits}{" "}
          credits. You have {estimate.credits_left}.
          {estimate.batch_limit !== null &&
            ` Your plan's batch limit: ${estimate.batch_limit} pages.`}
        </p>
        {!estimate.within_limit && (
          <p className="note error">
            This batch is larger than your plan allows. Remove rows, or move to a bigger plan.
          </p>
        )}
        <p className="muted">
          Credits are reserved now and charged only for pages delivered. Pages that fail the fact
          check, or a writing failure, use nothing.
        </p>
        {job && <JobState job={job} />}
        {batch.status === "checking" && <p role="status">Checking the pages for free…</p>}
        {!writing && batch.pages.some((p) => !p.generated) && estimate.pages > 0 && (
          <GenerateForm brand={brand.id} template={template.id} batch={batch.id}>
            <p className="muted">
              Writes {batch.pages.filter((p) => !p.generated).length} page(s).
            </p>
          </GenerateForm>
        )}
      </section>
      {batch.pages.length > 0 && <Checks batch={batch} />}
      {preview && preview.pages.length > 0 && <PreviewPages preview={preview} />}
      {preview && (
        <section className={`card ${styles.step}`} aria-labelledby="output-title">
          <h2 id="output-title">5 Output</h2>
          <p className="muted">
            One ZIP with an HTML and a text file per page, the list of addresses, a sitemap snippet,
            a hub page and a README of what to check. Kyro never publishes.
          </p>
          {preview.blocked && <p className="note error">{preview.blocked}</p>}
          {exportLock ? (
            <LockedButton lock={exportLock}>Download ZIP</LockedButton>
          ) : (
            preview.can_export && (
              <a
                className="button primary"
                href={`/page-builder/export?brand=${brand.id}&batch=${batch.id}`}
              >
                Download ZIP
              </a>
            )
          )}
        </section>
      )}
      {observed && <Verification brand={brand} template={template} observed={observed} />}
    </>
  );
}

function JobState({ job }: { job: PagesJob }) {
  if (job.status === "queued" || job.status === "running")
    return (
      <p role="status">
        Writing {job.pages} page(s). {job.credits} credits are reserved.
      </p>
    );
  if (job.status === "failed")
    return (
      <p className="note error" role="alert">
        {(job.error_code && JOB[job.error_code]) ?? "Writing failed. Nothing was charged."}
      </p>
    );
  return (
    <p className="note info" role="status">
      Written. {job.credits} credits charged for the pages delivered.
    </p>
  );
}

function Checks({ batch }: { batch: PageBatch }) {
  const limits = batch.thresholds ?? {};
  return (
    <section className={`card ${styles.step}`} aria-labelledby="checks-title">
      <h2 id="checks-title">4 Pages and checks</h2>
      <p className="muted">
        Free checks: similarity below {String(limits.similarity_max ?? "")}, unique text at least{" "}
        {percent(Number(limits.unique_share_min))}, at least {String(limits.facts_min ?? "")} unique
        facts. The thresholds were calibrated on labelled pages; they are not a guarantee.
      </p>
      {batch.warning && <p className="note error">{batch.warning}</p>}
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Address</th>
              <th scope="col">Similarity</th>
              <th scope="col">Unique text</th>
              <th scope="col">Facts</th>
              <th scope="col">Result</th>
            </tr>
          </thead>
          <tbody>
            {batch.pages.map((page) => (
              <tr key={page.id}>
                <td>
                  {page.slug}
                  <div className="muted">{page.generated ? "Written" : "Not written yet"}</div>
                </td>
                <td>{page.checks.similarity.toFixed(2)}</td>
                <td>{percent(page.checks.unique_share)}</td>
                <td>{page.checks.facts}</td>
                <td>
                  {page.flagged ? (
                    <span className="tag warning">
                      {page.checks.flags.map((f) => FLAGS[f]).join(", ")}
                    </span>
                  ) : (
                    <span className="tag success">OK</span>
                  )}
                  {page.checks.slug_problem && (
                    <div className="muted">{SLUG[page.checks.slug_problem]}</div>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

function Counter({ used, max }: { used: number; max: number }) {
  return (
    <span className={used > max ? `${styles.counter} ${styles.over}` : styles.counter}>
      {used}/{max}
    </span>
  );
}

function PreviewPages({ preview }: { preview: PagePreview }) {
  return (
    <section className={`card ${styles.step}`} aria-labelledby="preview-title">
      <h2 id="preview-title">Preview</h2>
      {preview.not_written > 0 && (
        <p className="muted">{preview.not_written} page(s) are not written yet.</p>
      )}
      {preview.pages.map((page) => (
        <details key={page.slug}>
          <summary>
            {page.title} {page.flagged && <span className="tag warning">Flagged</span>}
          </summary>
          <dl>
            <dt>Address</dt>
            <dd>{page.url}</dd>
            <dt>
              Meta and social title{" "}
              <Counter used={page.meta_title_chars} max={preview.meta_title_max} />
            </dt>
            <dd>{page.meta_title}</dd>
            <dt>
              Meta and social description{" "}
              <Counter used={page.description_chars} max={preview.description_max} />
            </dt>
            <dd>{page.description}</dd>
            <dt>Schema</dt>
            <dd>{page.schema_types.length ? page.schema_types.join(", ") : "None"}</dd>
          </dl>
          <p>{page.opening}</p>
          <ul>
            {page.facts.map((fact) => (
              <li key={fact}>{fact}</li>
            ))}
          </ul>
          {page.faq.map((q) => (
            <p key={q.question}>
              <strong>{q.question}</strong> {q.answer}
            </p>
          ))}
          {page.placeholders.length > 0 && (
            <p className="note error">
              Replace before publishing:{" "}
              {page.placeholders.map((mark) => (
                <span key={mark} className={styles.mark}>
                  {mark}{" "}
                </span>
              ))}
            </p>
          )}
        </details>
      ))}
    </section>
  );
}

function Verification({
  brand,
  template,
  observed,
}: {
  brand: Brand;
  template: PageTemplate;
  observed: PatternObservation;
}) {
  return (
    <section className={`card ${styles.step}`} aria-labelledby="verify-title">
      <h2 id="verify-title">6 Verification</h2>
      <p>
        <span className="tag">{OBSERVED[observed.state]}</span> {observed.note}
      </p>
      {observed.detected_at && (
        <p className="muted">
          {observed.live_pages} page(s) found on your site by their address pattern. First found{" "}
          {dateTime(observed.detected_at)}.
        </p>
      )}
      {observed.state !== "not_live" && (
        <p>
          Mentioned before: {percent(observed.before.rate)} · after: {percent(observed.after.rate)}{" "}
          on {observed.questions.length} question(s), {observed.weeks_after} week(s) after.
        </p>
      )}
      {observed.detected_at &&
        (template.status === "open" || template.status === "in_progress") && (
          <ConfirmApplied brand={brand.id} template={template.id} />
        )}
      <p className="muted">
        Verified is set only when the bands before and after do not overlap, after at least two
        weekly snapshots. It is an observation, not proof of cause.
      </p>
    </section>
  );
}
