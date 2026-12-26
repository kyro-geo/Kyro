"use client";

import { type ReactNode, useActionState, useState } from "react";

import { blocks, type Inline } from "@/lib/blog";

import {
  type BlogState,
  confirmPublished,
  discard,
  liveUrl,
  pullRequest,
  restore,
} from "./actions";
import styles from "./blog.module.css";

type Action = (state: BlogState, form: FormData) => Promise<BlogState>;

function Answer({ state }: { state: BlogState }) {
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

/** A form that posts to one server action and shows the API's answer under it. */
export function Act({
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
  const [state, submit, pending] = useActionState<BlogState, FormData>(action, {});
  return (
    <form action={submit} className={styles.form}>
      {Object.entries(fields).map(([name, value]) => (
        <input key={name} type="hidden" name={name} value={value} />
      ))}
      {children}
      <button className={primary ? `button ${styles.generate}` : "button"} disabled={pending}>
        {pending ? busy : label}
      </button>
      <Answer state={state} />
    </form>
  );
}

function Text({ parts }: { parts: Inline[] }) {
  return parts.map((part, i) => (part.mark ? <mark key={i}>{part.text}</mark> : part.text));
}

/** The preview: built from data, never from HTML, so pasted markup cannot run (SEC-6). */
export function Preview({ body }: { body: string }) {
  return (
    <div className={styles.preview} aria-label="Preview">
      {blocks(body).map((block, i) => {
        if (block.kind === "heading") {
          const Tag = `h${block.level + 1}` as "h2" | "h3" | "h4";
          return (
            <Tag key={i}>
              <Text parts={block.text} />
            </Tag>
          );
        }
        if (block.kind === "list") {
          const List = block.ordered ? "ol" : "ul";
          return (
            <List key={i}>
              {block.items.map((item, j) => (
                <li key={j}>
                  <Text parts={item} />
                </li>
              ))}
            </List>
          );
        }
        if (block.kind === "code") return <pre key={i}>{block.text}</pre>;
        if (block.kind === "quote")
          return (
            <blockquote key={i}>
              <Text parts={block.text} />
            </blockquote>
          );
        return (
          <p key={i}>
            <Text parts={block.text} />
          </p>
        );
      })}
    </div>
  );
}

export function Restore({
  brand,
  draft,
  version,
}: {
  brand: string;
  draft: string;
  version: number;
}) {
  return (
    <Act
      action={restore}
      fields={{ brand, draft, version: String(version) }}
      label="Restore"
      busy="Restoring…"
    />
  );
}

export function PullRequest({ brand, draft }: { brand: string; draft: string }) {
  return (
    <Act
      action={pullRequest}
      fields={{ brand, draft }}
      label="Open GitHub pull request"
      busy="Opening…"
      primary
    />
  );
}

export function LiveUrl({ brand, draft }: { brand: string; draft: string }) {
  return (
    <Act action={liveUrl} fields={{ brand, draft }} label="Check this page" busy="Checking…">
      <label htmlFor="live-url">Published at</label>
      <input id="live-url" name="url" type="url" required placeholder="https://" maxLength={2000} />
    </Act>
  );
}

export function ConfirmPublished({ brand, draft }: { brand: string; draft: string }) {
  return (
    <Act
      action={confirmPublished}
      fields={{ brand, draft }}
      label="Yes, this is my article"
      busy="Saving…"
      primary
    />
  );
}

/** Discarding cannot be undone, so the owner ticks a box first (FR-5.5). */
export function Discard({
  brand,
  draft,
  written,
}: {
  brand: string;
  draft: string;
  written: boolean;
}) {
  const [sure, setSure] = useState(false);
  const [state, submit, pending] = useActionState<BlogState, FormData>(discard, {});
  return (
    <form action={submit} className={styles.form}>
      <input type="hidden" name="brand" value={brand} />
      <input type="hidden" name="draft" value={draft} />
      <p className="muted">
        Discarding deletes this draft and all its versions. It cannot be undone.
        {written &&
          " If you have not copied or exported it, the credits come back, for a limited number of discards a month."}
      </p>
      <label className={styles.check}>
        <input type="checkbox" checked={sure} onChange={(event) => setSure(event.target.checked)} />
        I understand this cannot be undone
      </label>
      <button className="button" disabled={!sure || pending}>
        {pending ? "Discarding…" : "Discard draft"}
      </button>
      <Answer state={state} />
    </form>
  );
}
