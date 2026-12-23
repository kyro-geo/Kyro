"use client";

import { type ReactNode, useActionState, useState } from "react";

import type { PageTemplate } from "@/lib/api";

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

export function DataForm({ brand, template }: { brand: string; template: PageTemplate }) {
  return (
    <Act
      action={createBatch}
      fields={{ brand, template: template.id }}
      label="Check rows"
      busy="Checking…"
      primary
    >
      <label>
        Rows as CSV, with the header row{" "}
        <code className={styles.code}>{template.columns.join(",")}</code>
        <textarea
          name="csv"
          rows={8}
          required
          defaultValue={template.columns.join(",") + "\n"}
          spellCheck={false}
        />
      </label>
    </Act>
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
      label="Generate pages"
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
