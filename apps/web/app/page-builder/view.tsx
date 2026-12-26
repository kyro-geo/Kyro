import { LockedButton } from "@/components/locks";
import { ListTable } from "@/components/list-table";
import { PriorityTag, StatusTag } from "@/components/tags";
import { Heading } from "@/components/info";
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

import {
  ConfirmApplied,
  CreateTemplate,
  DataForm,
  GenerateForm,
  Pages,
  TemplateForm,
} from "./forms";
import styles from "./page-builder.module.css";

type Props = {
  brand: Brand;
  /** `last_check`: the result of the latest checked batch, when the API sends it. */
  patterns: (PagePatterns & { last_check?: { passed: number; total: number } }) | "error";
  lock: Lock | null;
  exportLock: Lock | null;
  template: PageTemplate | null;
  batch: PageBatch | null;
  job: PagesJob | null;
  preview: PagePreview | null;
  observed: PatternObservation | null;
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
  const last = patterns === "error" ? undefined : patterns.last_check;
  const check = batch?.pages.length
    ? { passed: batch.pages.filter((p) => !p.flagged).length, total: batch.pages.length }
    : last;
  return (
    <div className={styles.page}>
      <div>
        <h1>Page Builder: service and area pages</h1>
        <p className="muted">Batches of real, different pages from one template</p>
      </div>
      <section className="card" aria-labelledby="before-title">
        <Heading id="before-title" title="Check before you publish">
          Publishing many near-identical pages can harm your whole site in search. Kyro only builds
          pages from real, different facts that you supply, and flags pages that look thin.
        </Heading>
        <p className="row">
          <span className="tag">
            {check
              ? `Thin-page check: ${check.passed} of ${check.total} pass`
              : "Thin-page check: free on every page"}
          </span>
          <span className="tag">
            {check ? "Unsupported numbers: 0" : "Unsupported numbers: never kept"}
          </span>
          <span className="tag">Each page needs one real, different fact from you</span>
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
  const heading = (
    <h2 id="patterns-title">
      Patterns <span className="muted">Repeating prompts that suit a set of pages</span>
    </h2>
  );
  return (
    <section className="card" aria-labelledby="patterns-title">
      {patterns.patterns.length === 0 ? (
        <>
          {heading}
          <p>
            No pattern yet. A pattern needs three or more tracked questions that differ only in a
            place, a service or an audience.
          </p>
        </>
      ) : (
        <ListTable
          noun="patterns"
          heading={heading}
          rows={patterns.patterns.map((p) => ({
            id: p.key,
            text: `${p.name} ${p.example}`,
            status: p.status,
            sort: {},
            row: (
              <tr key={p.key}>
                <td>
                  <strong>{p.name}</strong>
                  {p.existing_pages > 0 && (
                    <div className="muted">
                      Your site already has {p.existing_pages} page(s) for this. Improve them first:{" "}
                      <a href="/improve">Open Improve Pages</a>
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
              <th scope="col">Matching prompts</th>
              <th scope="col">Example</th>
              <th scope="col">Priority</th>
              <th scope="col">Status</th>
              <th scope="col">Action</th>
            </tr>
          </thead>
        </ListTable>
      )}
      {patterns.patterns.length > 0 && (
        <p className="muted">Patterns need three or more similar prompts.</p>
      )}
      {patterns.single_location && patterns.patterns.length > 0 && (
        <p className="muted">
          You have no location pattern. A few strong pages beat many thin ones.
        </p>
      )}
    </section>
  );
}

function TemplateSteps({ brand, template, batch }: Props & { template: PageTemplate }) {
  return (
    <>
      <section className={`card ${styles.step}`} aria-labelledby="template-title">
        <Heading
          id="template-title"
          title={<>1 Template: {template.pattern}</>}
          about="the template"
        >
          Fixed text stays the same on every page. Highlighted parts change per page. Replace every
          [DESCRIBE …] with your own words before you publish.
        </Heading>
        <Sample template={template} brand={brand.name ?? brand.domain} />
        <details>
          <summary>Edit the template</summary>
          <TemplateForm brand={brand.id} template={template} />
        </details>
      </section>
      <section className={`card ${styles.step}`} aria-labelledby="data-title">
        <Heading id="data-title" title="2 Data">
          One row per page. Each row needs real facts that differ from the other rows, separated by
          semicolons.
          {template.location && " Tick only places you really serve."} Rows without unique data are
          rejected before any credit is used.
        </Heading>
        <DataForm
          key={batch?.id ?? template.id}
          brand={brand.id}
          template={template}
          batch={batch}
        />
      </section>
    </>
  );
}

/** The page's fixed text, with the parts that change marked. */
function Sample({ template, brand }: { template: PageTemplate; brand: string }) {
  const { body } = template;
  const text = (value: string) =>
    value
      .replace(/\{\{\s*brand\s*\}\}/g, brand)
      .split(/(\{\{[^}]*\}\})/)
      .map((part, i) =>
        i % 2 ? (
          <mark key={i} className={styles.part}>
            {part}
          </mark>
        ) : (
          part
        ),
      );
  return (
    <div className={styles.sample}>
      <strong>{text(body.title)}</strong>
      <strong>{text(body.facts_heading)}</strong>
      <ul>
        <li>
          <mark className={styles.part}>{"{{ unique facts }}"}</mark>
        </li>
      </ul>
      {body.sections.map((section) => (
        <div key={section.heading}>
          <strong>{text(section.heading)}</strong>
          <p>{text(section.text)}</p>
        </div>
      ))}
      {body.faq && <strong>{text(body.faq_question)}</strong>}
    </div>
  );
}

function BatchSteps(props: Props & { template: PageTemplate; batch: PageBatch }) {
  const { brand, template, batch, job, preview, observed, exportLock } = props;
  const estimate = batch.estimate;
  const writing = batch.status === "generating" || batch.status === "checking";
  return (
    <>
      <section className={`card ${styles.step}`} aria-labelledby="estimate-title">
        <Heading id="estimate-title" title="3 Estimate and confirm">
          Credits are reserved now and charged only for pages delivered. Pages that fail the fact
          check, or a writing failure, use nothing.
        </Heading>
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
      {batch.pages.length > 0 && <Checks batch={batch} preview={preview} />}
      {preview && (
        <section className={`card ${styles.step}`} aria-labelledby="output-title">
          <Heading id="output-title" title="5 Output">
            One ZIP with an HTML and a text file per page, the list of addresses, a sitemap snippet,
            a hub page and a README of what to check. Kyro never publishes.
          </Heading>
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

function Checks({ batch, preview }: { batch: PageBatch; preview: PagePreview | null }) {
  const limits = batch.thresholds ?? {};
  return (
    <section className={`card ${styles.step}`} aria-labelledby="checks-title">
      <Heading id="checks-title" title="4 Pages and checks">
        Free checks: similarity below {String(limits.similarity_max ?? "")}, unique text at least{" "}
        {percent(Number(limits.unique_share_min))}, at least {String(limits.facts_min ?? "")} unique
        facts. The thresholds were calibrated on labelled pages; they are not a guarantee.
      </Heading>
      {batch.warning && <p className="note error">{batch.warning}</p>}
      <Pages batch={batch} preview={preview} />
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
      <Heading id="verify-title" title="6 Verification">
        Verified is set only when the bands before and after do not overlap, after at least two
        weekly snapshots. It is an observation, not proof of cause.
      </Heading>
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
    </section>
  );
}
