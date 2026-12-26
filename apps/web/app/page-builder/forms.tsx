"use client";

import { type ReactNode, useActionState, useState } from "react";

import type { PageBatch, PagePreview, PageTemplate } from "@/lib/api";
import { emptyRow, fromCsv, labelOf, type Row, rowsOf, toCsv } from "@/lib/page-rows";

import {
  type BuilderState,
  confirmApplied,
  createBatch,
  createTemplate,
  generate,
  saveTemplate,
} from "./actions";
import styles from "./page-builder.module.css";

type Action = (state: BuilderState, form: FormData) => Promise<BuilderState>;

function Answer({ state }: { state: BuilderState }) {
  if (state.error)
    return (
      <p className="note error" role="alert">
        {state.error}
      </p>
    );
  return state.done ? (
    <p className="note info" role="status">
      {state.done}
    </p>
  ) : null;
}

function Act({
  action,
  fields,
  label,
  busy,
  primary,
  children,
}: {
  action: Action;
  fields: Record<string, string>;
  label: string;
  busy: string;
  primary?: boolean;
  children?: ReactNode;
}) {
  const [state, submit, pending] = useActionState<BuilderState, FormData>(action, {});
  return (
    <form action={submit} className={styles.form}>
      {Object.entries(fields).map(([name, value]) => (
        <input key={name} type="hidden" name={name} value={value} />
      ))}
      {children}
      <button className={primary ? "button primary" : "button"} disabled={pending}>
        {pending ? busy : label}
      </button>
      <Answer state={state} />
    </form>
  );
}

export function CreateTemplate({ brand, pattern }: { brand: string; pattern: string }) {
  return (
    <Act
      action={createTemplate}
      fields={{ brand, pattern }}
      label="Create template"
      busy="Creating…"
    />
  );
}

/** The fixed text of every page. Only placeholders like {{ city }} change per page (FR-6.2). */
export function TemplateForm({ brand, template }: { brand: string; template: PageTemplate }) {
  const body = template.body;
  const [faq, setFaq] = useState(body.faq);
  const sections = [...body.sections, { heading: "", text: "" }].slice(0, 4);
  return (
    <Act
      action={saveTemplate}
      fields={{ brand, template: template.id }}
      label="Save template"
      busy="Saving…"
    >
      <label>
        Page title
        <input name="title" defaultValue={body.title} required maxLength={300} />
      </label>
      <label>
        Address pattern
        <input name="slug_pattern" defaultValue={template.slug_pattern} required maxLength={200} />
      </label>
      <label>
        Folder on your site
        <input name="hub_path" defaultValue={template.hub_path} maxLength={200} />
      </label>
      <label>
        Heading above the row&apos;s facts
        <input name="facts_heading" defaultValue={body.facts_heading} required maxLength={300} />
      </label>
      {sections.map((section, i) => (
        <fieldset key={i} className={styles.section}>
          <legend>Fixed section {i + 1}</legend>
          <label>
            Heading
            <input name="heading" defaultValue={section.heading} maxLength={300} />
          </label>
          <label>
            Text
            <textarea name="text" defaultValue={section.text} rows={3} maxLength={2000} />
          </label>
        </fieldset>
      ))}
      <label className={styles.check}>
        <input
          type="checkbox"
          name="faq"
          checked={faq}
          onChange={(event) => setFaq(event.target.checked)}
        />
        Add one FAQ answer per page, written from that row&apos;s facts
      </label>
      {faq && (
        <label>
          FAQ question
          <input name="faq_question" defaultValue={body.faq_question} maxLength={300} />
        </label>
      )}
      <label>
        Meta title
        <input name="meta_title" defaultValue={body.meta_title} required maxLength={300} />
      </label>
      <label>
        Hub page title
        <input name="hub_title" defaultValue={body.hub_title} required maxLength={300} />
      </label>
    </Act>
  );
}

const RESULT = { ok: "OK", rejected: "Rejected", duplicate: "Duplicate" } as const;
const RESULT_TAG = { ok: "tag success", rejected: "tag error", duplicate: "tag warning" } as const;

/** One row per page, edited in a table and sent as CSV. Kyro checks the rows, free (FR-6.3). */
export function DataForm({
  brand,
  template,
  batch,
}: {
  brand: string;
  template: PageTemplate;
  batch: PageBatch | null;
}) {
  const columns = template.columns;
  const [rows, setRows] = useState<Row[]>(() =>
    batch?.rows.length ? rowsOf(batch, columns) : [emptyRow(columns), emptyRow(columns)],
  );
  const [touched, setTouched] = useState(false);
  const [said, setSaid] = useState("");
  const change = (at: number, column: string, value: string) => {
    setTouched(true);
    setRows(rows.map((row, i) => (i === at ? { ...row, [column]: value } : row)));
  };
  const filled = rows.filter((row) =>
    columns.some((column) => column !== "serves_place" && row[column]?.trim()),
  );
  return (
    <Act
      action={createBatch}
      fields={{ brand, template: template.id, csv: toCsv(columns, filled) }}
      label="Check rows"
      busy="Checking…"
      primary
    >
      <div className="scroll">
        <table className={styles.rows}>
          <thead>
            <tr>
              {columns.map((column) => (
                <th key={column} scope="col">
                  {labelOf(column)}
                </th>
              ))}
              <th scope="col">Check</th>
              <th scope="col">
                <span className="hidden-text">Remove</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row, i) => {
              const checked = touched ? undefined : batch?.rows[i];
              return (
                <tr key={i}>
                  {columns.map((column) => (
                    <td key={column}>
                      {column === "serves_place" ? (
                        <input
                          type="checkbox"
                          aria-label={`${labelOf(column)}, row ${i + 1}`}
                          checked={row[column] === "yes"}
                          onChange={(e) => change(i, column, e.target.checked ? "yes" : "no")}
                        />
                      ) : column === "facts" ? (
                        <textarea
                          rows={2}
                          aria-label={`${labelOf(column)}, row ${i + 1}`}
                          value={row[column] ?? ""}
                          onChange={(e) => change(i, column, e.target.value)}
                        />
                      ) : (
                        <input
                          aria-label={`${labelOf(column)}, row ${i + 1}`}
                          value={row[column] ?? ""}
                          onChange={(e) => change(i, column, e.target.value)}
                        />
                      )}
                    </td>
                  ))}
                  <td>
                    {checked ? (
                      <>
                        <span className={RESULT_TAG[checked.validation]}>
                          {RESULT[checked.validation]}
                        </span>
                        {checked.reason && <div className="muted">{checked.reason}</div>}
                      </>
                    ) : (
                      <span className="muted">Not checked</span>
                    )}
                  </td>
                  <td>
                    <button
                      type="button"
                      className="link"
                      aria-label={`Remove row ${i + 1}`}
                      onClick={() => {
                        setTouched(true);
                        setRows(rows.filter((_, at) => at !== i));
                      }}
                    >
                      ✕
                    </button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <div className="row">
        <button
          type="button"
          onClick={() => {
            setTouched(true);
            setRows([...rows, emptyRow(columns)]);
          }}
        >
          Add row
        </button>
        <label className="button">
          Upload CSV
          <input
            type="file"
            accept=".csv,text/csv"
            className="hidden-text"
            onChange={async (event) => {
              const file = event.target.files?.[0];
              event.target.value = "";
              if (!file) return;
              if (file.size > 500_000) return setSaid("That file is too large.");
              const read = fromCsv(await file.text(), columns);
              if (!read) return setSaid(`The first line must be: ${columns.join(",")}`);
              setTouched(true);
              setRows(read);
              setSaid(`${read.length} rows read.`);
            }}
          />
        </label>
        <a
          className="button"
          download="kyro-pages-template.csv"
          href={`data:text/csv;charset=utf-8,${encodeURIComponent(toCsv(columns, []))}`}
        >
          Download CSV template
        </a>
        <span className="muted" role="status">
          {said}
        </span>
      </div>
    </Act>
  );
}

const FLAGS: Record<string, string> = {
  similar: "Too similar to another page",
  low_unique_share: "Low unique share",
  few_facts: "Too few unique facts",
};
const SLUG: Record<string, string> = {
  collision: "Two pages would take this address",
  exists: "Your site already has this address",
};

/** The checked pages, and one of them in full. */
export function Pages({ batch, preview }: { batch: PageBatch; preview: PagePreview | null }) {
  const [at, setAt] = useState(0);
  const shown = preview?.pages ?? [];
  const page = shown[Math.min(at, shown.length - 1)];
  const step = (by: number) => setAt((at + by + shown.length) % shown.length);
  return (
    <>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">Page</th>
              <th scope="col">Status</th>
              <th scope="col">Similarity</th>
              <th scope="col">Unique text</th>
              <th scope="col">Unique facts</th>
              <th scope="col">Placeholders</th>
              <th scope="col">Issues</th>
              <th scope="col">
                <span className="hidden-text">Preview</span>
              </th>
            </tr>
          </thead>
          <tbody>
            {batch.pages.map((row) => {
              const open = shown.findIndex((p) => p.slug === row.slug);
              const marks = open < 0 ? 0 : shown[open]!.placeholders.length;
              const issues = [
                ...row.checks.flags.map((flag) => FLAGS[flag] ?? flag),
                row.checks.slug_problem && (SLUG[row.checks.slug_problem] ?? "Check the address"),
                marks > 0 && `${marks} ${marks === 1 ? "placeholder" : "placeholders"} to fill`,
              ].filter(Boolean);
              return (
                <tr key={row.id}>
                  <td>
                    <strong>{row.slug}</strong>
                    {!row.generated && <div className="muted">Not written yet</div>}
                  </td>
                  <td>
                    <span className={issues.length ? "tag warning" : "tag success"}>
                      {issues.length ? "Flagged" : "Ready"}
                    </span>
                  </td>
                  <td>{row.checks.similarity.toFixed(2)}</td>
                  <td>{Math.round(row.checks.unique_share * 100)}%</td>
                  <td>{row.checks.facts}</td>
                  <td>{open < 0 ? "–" : marks}</td>
                  <td className="muted">{issues.join(", ") || "None"}</td>
                  <td>
                    {open >= 0 && (
                      <button
                        type="button"
                        aria-label={`Preview: ${row.title}`}
                        aria-pressed={open === at}
                        onClick={() => setAt(open)}
                      >
                        Preview
                      </button>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      {preview && page && (
        <section aria-label="Preview" className={styles.step}>
          <h3>
            Preview{" "}
            <span className="muted">
              Page {Math.min(at, shown.length - 1) + 1} of {shown.length}
            </span>
          </h3>
          <div className={styles.preview}>
            <article>
              <h4>{page.title}</h4>
              <p>{page.opening}</p>
              <ul>
                {page.facts.map((fact) => (
                  <li key={fact}>{fact}</li>
                ))}
              </ul>
              {page.faq.map((q) => (
                <p key={q.question}>
                  <strong>{q.question}</strong>
                  <br />
                  {q.answer}
                </p>
              ))}
              {page.placeholders.length > 0 && (
                <p className="note">
                  Replace before publishing:{" "}
                  {page.placeholders.map((mark) => (
                    <span key={mark} className={styles.mark}>
                      {mark}{" "}
                    </span>
                  ))}
                </p>
              )}
            </article>
            <dl>
              <dt>Address</dt>
              <dd>{page.url}</dd>
              <dt>
                Title <Counter used={page.meta_title_chars} max={preview.meta_title_max} />
              </dt>
              <dd>{page.meta_title}</dd>
              <dt>
                Description <Counter used={page.description_chars} max={preview.description_max} />
              </dt>
              <dd>{page.description}</dd>
              <dt>Schema</dt>
              <dd>{page.schema_types.length ? page.schema_types.join(", ") : "None"}</dd>
            </dl>
          </div>
          <div className="row">
            <button type="button" onClick={() => step(-1)}>
              Previous
            </button>
            <button type="button" onClick={() => step(1)}>
              Next
            </button>
          </div>
        </section>
      )}
    </>
  );
}

function Counter({ used, max }: { used: number; max: number }) {
  return (
    <span className={used > max ? `${styles.counter} ${styles.over}` : styles.counter}>
      {used}/{max}
    </span>
  );
}

/** One key per open page: a double click reuses it and never reserves twice (BR-12). */
export function GenerateForm({
  brand,
  template,
  batch,
  children,
}: {
  brand: string;
  template: string;
  batch: string;
  children: ReactNode;
}) {
  const [key] = useState(() => `pages-${crypto.randomUUID()}`);
  return (
    <Act
      action={generate}
      fields={{ brand, template, batch, key }}
      label="Confirm and generate"
      busy="Reserving…"
      primary
    >
      {children}
    </Act>
  );
}

export function ConfirmApplied({ brand, template }: { brand: string; template: string }) {
  return (
    <Act
      action={confirmApplied}
      fields={{ brand, template }}
      label="I've published them"
      busy="Saving…"
    />
  );
}
