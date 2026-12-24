"use client";

import { type ReactNode, useActionState, useEffect, useRef, useState } from "react";

import type { ArticleDraft } from "@/lib/api";
import { apply, blocks, type Inline, type Mark, placeholders, words } from "@/lib/blog";

import {
  type BlogState,
  confirmPublished,
  copyArticle,
  discard,
  generate,
  liveUrl,
  pullRequest,
  restore,
  save,
  startOwn,
  suggestMetadata,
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

/** One key per open page: a double click reuses it and never reserves twice (BR-12). */
function useKey(prefix: string) {
  const [key] = useState(() => `${prefix}-${crypto.randomUUID()}`);
  return key;
}

export function Generate({
  brand,
  task,
  credits,
  children,
}: {
  brand: string;
  task: string;
  credits: number;
  children: ReactNode;
}) {
  const key = useKey(`article-${task}`);
  return (
    <Act
      action={generate}
      fields={{ brand, task, key }}
      label={`Generate with AI · ${credits} credits`}
      busy="Starting…"
      primary
    >
      {children}
    </Act>
  );
}

export function WriteOwn({
  brand,
  task,
  topic,
  prompts,
}: {
  brand: string;
  task: string;
  topic: string;
  prompts: string[];
}) {
  const [state, submit, pending] = useActionState<BlogState, FormData>(startOwn, {});
  return (
    <form action={submit} className={styles.form}>
      <input type="hidden" name="brand" value={brand} />
      <input type="hidden" name="task" value={task} />
      {prompts.map((id) => (
        <input key={id} type="hidden" name="prompt" value={id} />
      ))}
      {task ? (
        <input type="hidden" name="topic" value={topic} />
      ) : (
        <>
          <label htmlFor="own-topic">Topic</label>
          <input id="own-topic" name="topic" required minLength={3} maxLength={200} />
        </>
      )}
      <button className="button" disabled={pending}>
        {pending ? "Opening…" : "Write my own · free"}
      </button>
      <Answer state={state} />
    </form>
  );
}

const count = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;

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

const TOOLS: [Mark, string][] = [
  ["h1", "H1"],
  ["h2", "H2"],
  ["h3", "H3"],
  ["bold", "Bold"],
  ["italic", "Italic"],
  ["ul", "List"],
  ["ol", "Numbered"],
  ["quote", "Quote"],
  ["code", "Code"],
];
const SEO: [string, string, number][] = [
  ["meta_title", "Meta title", 60],
  ["meta_description", "Meta description", 160],
  ["focus_keyword", "Focus keyword", 80],
  ["slug", "Slug", 80],
  ["canonical_url", "Canonical URL", 300],
  ["og_title", "Social title", 90],
  ["og_description", "Social description", 200],
];

/**
 * The editor (FR-5.5): Markdown with a toolbar and a preview, saved a few seconds after typing
 * stops. Each save is a version; an editor left open elsewhere gets the API's conflict.
 */
export function Editor({
  brand,
  draft,
  side,
}: {
  brand: string;
  draft: ArticleDraft;
  side: { id: string; label: string; node: ReactNode }[];
}) {
  const [title, setTitle] = useState(draft.title);
  const [body, setBody] = useState(draft.body);
  const [seo, setSeo] = useState<Record<string, string>>(
    Object.fromEntries(Object.entries(draft.seo ?? {}).map(([k, v]) => [k, String(v ?? "")])),
  );
  const [version, setVersion] = useState(draft.version);
  const [status, setStatus] = useState<BlogState>({});
  const [mode, setMode] = useState<"write" | "preview">("write");
  const [tab, setTab] = useState("seo");
  const area = useRef<HTMLTextAreaElement>(null);
  const first = useRef(true);
  const metadataKey = useKey(`metadata-${draft.id}-${draft.version}`);

  useEffect(() => {
    if (first.current) {
      first.current = false;
      return;
    }
    setStatus({ done: "Saving…" });
    const timer = setTimeout(async () => {
      const clean = Object.fromEntries(Object.entries(seo).filter(([, v]) => v.trim()));
      const answer = await save(brand, draft.id, {
        title,
        body,
        seo: clean,
        base_version: version,
      });
      if (answer.version) setVersion(answer.version);
      setStatus(answer);
    }, 2500);
    return () => clearTimeout(timer);
    // Saving follows the owner's typing only; the version is read, not watched.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [title, body, seo]);

  const mark = (which: Mark) => {
    const box = area.current;
    if (!box) return;
    const next = apply(body, box.selectionStart, box.selectionEnd, which);
    setBody(next.value);
    requestAnimationFrame(() => {
      box.focus();
      box.setSelectionRange(next.start, next.end);
    });
  };

  const seoPanel = (
    <div className={styles.fields}>
      {SEO.map(([key, label, max]) => (
        <div key={key}>
          <label htmlFor={`seo-${key}`}>
            {label}{" "}
            <span className="muted">
              {(seo[key] ?? "").length}/{max}
            </span>
          </label>
          <input
            id={`seo-${key}`}
            value={seo[key] ?? ""}
            maxLength={key === "canonical_url" ? 300 : max + 40}
            onChange={(event) => setSeo({ ...seo, [key]: event.target.value })}
          />
        </div>
      ))}
      <Act
        action={suggestMetadata}
        fields={{ brand, draft: draft.id, key: metadataKey }}
        label="Suggest metadata · 1 credit"
        busy="Suggesting…"
      />
      <p className="muted">Charged only when the title and description pass the fact check.</p>
    </div>
  );
  const seoTab = { id: "seo", label: "SEO", node: seoPanel };
  const panels = [seoTab, ...side];
  const shown = panels.find((panel) => panel.id === tab) ?? seoTab;

  return (
    <div className={styles.editor}>
      <section className="card" aria-label="Article">
        <label htmlFor="article-title">Title</label>
        <input
          id="article-title"
          value={title}
          maxLength={200}
          onChange={(event) => setTitle(event.target.value)}
        />
        <div className={styles.toolbar} role="toolbar" aria-label="Formatting">
          {TOOLS.map(([which, label]) => (
            <button
              key={which}
              type="button"
              disabled={mode === "preview"}
              onClick={() => mark(which)}
            >
              {label}
            </button>
          ))}
          <span className="push" />
          <button type="button" aria-pressed={mode === "write"} onClick={() => setMode("write")}>
            Write
          </button>
          <button
            type="button"
            aria-pressed={mode === "preview"}
            onClick={() => setMode("preview")}
          >
            Preview
          </button>
        </div>
        {mode === "write" ? (
          <textarea
            ref={area}
            aria-label="Article text, Markdown"
            className={styles.body}
            value={body}
            maxLength={60_000}
            dir="auto"
            onChange={(event) => setBody(event.target.value)}
          />
        ) : (
          <Preview body={body} />
        )}
        <p className="muted" aria-live="polite">
          {words(body)} words · {count(placeholders(body), "placeholder")} to replace · version{" "}
          {version}
          {status.done ? ` · ${status.done}` : ""}
        </p>
        {status.error && (
          <p className="note error" role="alert">
            {status.error} Reload the page to see the latest version.
          </p>
        )}
      </section>
      <aside className="card" aria-label="Side panel">
        <div className="tabs" role="tablist" aria-label="Side panel">
          {panels.map((panel) => (
            <button
              key={panel.id}
              type="button"
              role="tab"
              aria-selected={panel.id === shown.id}
              onClick={() => setTab(panel.id)}
            >
              {panel.label}
            </button>
          ))}
        </div>
        <div role="tabpanel" aria-label={shown.label}>
          {shown.node}
        </div>
      </aside>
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

/** Copy: Kyro records it, then puts the Markdown on the clipboard. The owner publishes. */
export function Copy({ brand, draft }: { brand: string; draft: string }) {
  const [state, submit, pending] = useActionState<BlogState, FormData>(copyArticle, {});
  const [copied, setCopied] = useState<string | null>(null);
  useEffect(() => {
    if (!state.copy) return;
    const text = `${state.copy.metadata}\n\n${state.copy.markdown}`;
    navigator.clipboard
      .writeText(text)
      .then(() => setCopied(`Copied. ${state.copy?.hint ?? ""}`))
      .catch(() => setCopied("Your browser blocked the clipboard. Download the file instead."));
  }, [state.copy]);
  return (
    <form action={submit} className={styles.form}>
      <input type="hidden" name="brand" value={brand} />
      <input type="hidden" name="draft" value={draft} />
      <button className="button primary" disabled={pending}>
        {pending ? "Copying…" : "Copy article"}
      </button>
      <Answer state={{ error: state.error, done: copied ?? undefined }} />
    </form>
  );
}

export function PullRequest({ brand, draft }: { brand: string; draft: string }) {
  return (
    <Act action={pullRequest} fields={{ brand, draft }} label="Open pull request" busy="Opening…">
      <label htmlFor="pr-path">File path (optional)</label>
      <input id="pr-path" name="path" placeholder="content/blog/<slug>.md" maxLength={300} />
    </Act>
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
