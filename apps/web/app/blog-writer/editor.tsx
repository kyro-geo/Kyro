"use client";

import { useRouter } from "next/navigation";
import { type ReactNode, useEffect, useRef, useState } from "react";

import { Info } from "@/components/info";
import type { ArticleDraft, Fact } from "@/lib/api";
import { placeholders, seoChecks, words } from "@/lib/blog";
import { safeLink, toMarkdown, toNodes } from "@/lib/rich";

import { type BlogState, copyArticle, save, startOwn, suggestMetadata } from "./actions";
import styles from "./blog.module.css";
import { Act, Preview, PullRequest } from "./forms";
import { EvidencePanel } from "../improve/tabs";

export type Panel = { id: string; label: string; node: ReactNode; open?: boolean };

const BLOCKS = [
  ["h1", "H1", "Heading 1"],
  ["h2", "H2", "Heading 2"],
  ["h3", "H3", "Heading 3"],
] as const;
const MARKS = [
  ["bold", "B", "Bold"],
  ["italic", "I", "Italic"],
  ["code", "code", "Code"],
  ["insertUnorderedList", "• List", "Bulleted list"],
  ["insertOrderedList", "1. List", "Numbered list"],
  ["blockquote", "Quote", "Quote"],
  ["pre", "Code Block", "Code block"],
  ["image", "Image", "Image"],
  ["link", "Link", "Link"],
] as const;

const count = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;
const AUTOSAVE = 1500;

/** The article: formatted text on screen, Markdown in storage. */
function Writing({
  initial,
  area,
  onChange,
}: {
  initial: string;
  area: React.RefObject<HTMLDivElement | null>;
  onChange: (markdown: string) => void;
}) {
  const first = useRef(initial);
  useEffect(() => {
    area.current?.replaceChildren(...toNodes(first.current));
    try {
      document.execCommand("defaultParagraphSeparator", false, "p");
    } catch {
      // Only the kind of a new line differs.
    }
  }, [area]);
  return (
    <div
      ref={area}
      className={styles.writing}
      contentEditable
      suppressContentEditableWarning
      role="textbox"
      aria-multiline="true"
      aria-label="Article text"
      dir="auto"
      onInput={(event) => onChange(toMarkdown(event.currentTarget))}
      onPaste={(event) => {
        // Plain text only: formatting from elsewhere never enters the page.
        event.preventDefault();
        document.execCommand("insertText", false, event.clipboardData.getData("text/plain"));
      }}
      onDrop={(event) => event.preventDefault()}
    />
  );
}

/**
 * The editor (FR-5.5), in the "Create and Publish Article" card. It opens blank for "Write my own"
 * and makes the draft at the first words. Each save is checked again, free; an editor left open
 * elsewhere gets the API's conflict.
 */
export function Editor({
  brand,
  draft,
  own,
  facts,
  panels,
  canExport,
  exportNote,
  github,
  pullNote,
  metadataCost,
  onCreated,
  after,
}: {
  brand: string;
  draft: ArticleDraft | null;
  own: boolean;
  facts: Fact[] | null;
  panels: Panel[];
  canExport: boolean;
  exportNote?: ReactNode;
  github: boolean;
  pullNote?: ReactNode;
  metadataCost: number;
  onCreated: (id: string) => void;
  after?: ReactNode;
}) {
  const router = useRouter();
  const read = (from: ArticleDraft | null) =>
    Object.fromEntries(Object.entries(from?.seo ?? {}).map(([k, v]) => [k, String(v ?? "")]));
  const [title, setTitle] = useState(draft?.title ?? "");
  const [body, setBody] = useState(draft?.body ?? "");
  const [seo, setSeo] = useState<Record<string, string>>(read(draft));
  const [status, setStatus] = useState<BlogState>({});
  const [preview, setPreview] = useState(false);
  const [full, setFull] = useState(false);
  const [tool, setTool] = useState<"image" | "link" | null>(null);
  const [address, setAddress] = useState("");
  const [alt, setAlt] = useState("");
  const [said, setSaid] = useState("");
  // Counts texts that came from the API (a restored version), so the writing area starts again.
  const [loaded, setLoaded] = useState(0);
  const [seen, setSeen] = useState(draft?.version ?? 0);
  const [metadataKey] = useState(() => `metadata-${crypto.randomUUID()}`);
  const area = useRef<HTMLDivElement>(null);
  const selection = useRef<Range | null>(null);
  const saved = useRef({ id: draft?.id ?? null, version: draft?.version ?? 0 });
  const latest = useRef({ title, body, seo });
  const changed = useRef(false);
  const saving = useRef<Promise<void> | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  if (draft && draft.version !== seen) {
    setSeen(draft.version);
    if (status.version !== draft.version && draft.version > (status.version ?? 0)) {
      setTitle(draft.title);
      setBody(draft.body);
      setSeo(read(draft));
      setLoaded(loaded + 1);
    }
  }
  useEffect(() => {
    if (!draft || draft.version <= saved.current.version) return;
    saved.current = { id: draft.id, version: draft.version };
    latest.current = { title: draft.title, body: draft.body, seo: read(draft) };
    changed.current = false;
  }, [draft]);

  async function store(): Promise<void> {
    while (changed.current) {
      changed.current = false;
      const value = latest.current;
      setStatus((now) => ({ version: now.version, done: "Saving…" }));
      if (!saved.current.id) {
        const plain = value.body.replace(/[#>*_`]/g, "").trim();
        const topic = (value.title.trim() || plain).slice(0, 120);
        if (topic.length < 3) return setStatus({});
        const urdu = /[\u0600-\u06ff]/.test(topic);
        const made = await startOwn(brand, topic, urdu ? "ur" : "en");
        if (!made.id) return setStatus({ error: made.error });
        saved.current = { id: made.id, version: made.version ?? 1 };
        onCreated(made.id);
      }
      const clean = Object.fromEntries(Object.entries(value.seo).filter(([, v]) => v.trim()));
      const answer = await save(brand, saved.current.id!, {
        title: value.title,
        body: value.body,
        seo: clean,
        base_version: saved.current.version,
      });
      if (answer.version) saved.current.version = answer.version;
      setStatus(answer);
      if (answer.error) return;
    }
    // The free checks, the schema and the version list come back with the page.
    router.replace(`/blog-writer?draft=${saved.current.id}`, { scroll: false });
    router.refresh();
  }
  /** Saves what is waiting now. A second call waits for the first. */
  async function flush(): Promise<void> {
    if (timer.current) clearTimeout(timer.current);
    if (saving.current) await saving.current;
    if (!changed.current) return;
    saving.current = store().finally(() => (saving.current = null));
    await saving.current;
  }
  const edit = (next: Partial<{ title: string; body: string; seo: Record<string, string> }>) => {
    latest.current = { ...latest.current, ...next };
    changed.current = true;
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(() => void flush(), AUTOSAVE);
  };
  useEffect(
    () => () => {
      if (timer.current) clearTimeout(timer.current);
    },
    [],
  );
  const write = (markdown: string) => {
    setBody(markdown);
    edit({ body: markdown });
  };

  function format(which: string) {
    area.current?.focus();
    if (which === "image" || which === "link") {
      const now = window.getSelection();
      selection.current = now?.rangeCount ? now.getRangeAt(0).cloneRange() : null;
      setAddress("");
      setAlt("");
      setTool(which);
      return;
    }
    if (/^(h[123]|blockquote|pre)$/.test(which)) document.execCommand("formatBlock", false, which);
    else if (which === "code") {
      const range = window.getSelection()?.rangeCount ? window.getSelection()!.getRangeAt(0) : null;
      if (range && area.current?.contains(range.commonAncestorContainer)) {
        const node = document.createElement("code");
        node.textContent = range.toString() || "code";
        range.deleteContents();
        range.insertNode(node);
      }
    } else document.execCommand(which);
    if (area.current) write(toMarkdown(area.current));
  }

  function insert() {
    const url = safeLink(address);
    if (!url) return setSaid("Enter a full web address, starting with https://");
    if (tool === "image" && !alt.trim()) return setSaid("Alt text is required for images.");
    const root = area.current;
    if (!root) return;
    let range = selection.current;
    if (!range || !root.contains(range.commonAncestorContainer)) {
      range = document.createRange();
      range.selectNodeContents(root.lastElementChild ?? root);
      range.collapse(false);
    }
    const node = document.createElement(tool === "image" ? "img" : "a");
    if (tool === "image") {
      node.setAttribute("src", url);
      node.setAttribute("alt", alt.trim());
    } else {
      node.setAttribute("href", url);
      node.textContent = range.toString() || url;
    }
    range.deleteContents();
    range.insertNode(node);
    setTool(null);
    setSaid("");
    write(toMarkdown(root));
  }

  async function copy() {
    await flush();
    if (!saved.current.id) return setSaid("Write something first.");
    const form = new FormData();
    form.set("brand", brand);
    form.set("draft", saved.current.id);
    const answer = await copyArticle({}, form);
    if (!answer.copy) return setSaid(answer.error ?? "It could not be copied. Try again.");
    try {
      await navigator.clipboard.writeText(answer.copy.markdown);
      setSaid(`Copied. ${answer.copy.hint}`);
    } catch {
      setSaid("Your browser blocked the clipboard. Download the file instead.");
    }
  }

  const seoField = (key: string, label: string, max?: number, hint?: string, long = false) => {
    const props = {
      id: `seo-${key}`,
      value: seo[key] ?? "",
      placeholder: hint,
      maxLength: max ? max + 40 : 300,
      onChange: (event: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => {
        const next = { ...seo, [key]: event.target.value };
        setSeo(next);
        edit({ seo: next });
      },
    };
    return (
      <div>
        <label htmlFor={props.id}>{label}</label>
        {long ? <textarea {...props} rows={3} /> : <input {...props} />}
        {max && (
          <span className="muted">
            {(seo[key] ?? "").length}/{max} characters
          </span>
        )}
      </div>
    );
  };
  const all: Panel[] = [
    {
      id: "evidence",
      label: "Evidence",
      open: true,
      node: facts ? (
        <EvidencePanel brand={brand} facts={facts} editable />
      ) : (
        <p className="muted">Your facts could not be loaded. Reload the page to try again.</p>
      ),
    },
    {
      id: "seo",
      label: "SEO",
      open: true,
      node: (
        <>
          <div className={styles.pair}>
            {seoField("meta_title", "Meta Title", 60)}
            {seoField("focus_keyword", "Focus Keyword")}
          </div>
          {seoField("meta_description", "Meta Description", 160, undefined, true)}
          <div className={styles.pair}>
            {seoField("slug", "URL Slug")}
            {seoField(
              "canonical_url",
              "Canonical URL (optional)",
              undefined,
              "https://example.com/article",
            )}
          </div>
          <h4>Open Graph (Social Sharing)</h4>
          <div className={styles.pair}>
            {seoField("og_title", "OG Title")}
            {seoField("og_description", "OG Description")}
          </div>
          <CheckList checks={seoChecks(seo, body)} />
          {own && draft && (
            <Act
              action={async (before, form) => {
                await flush();
                return suggestMetadata(before, form);
              }}
              fields={{ brand, draft: draft.id, key: `${metadataKey}-${draft.version}` }}
              label={`Suggest metadata (${count(metadataCost, "credit")})`}
              busy="Suggesting…"
            />
          )}
        </>
      ),
    },
    ...panels,
  ];
  const id = draft?.id;

  return (
    <div className={full ? styles.full : styles.editor}>
      <input
        aria-label="Article title"
        placeholder="Article title"
        value={title}
        maxLength={200}
        onChange={(event) => {
          setTitle(event.target.value);
          edit({ title: event.target.value });
        }}
      />
      <div className={styles.box}>
        <div className={styles.toolbar} role="toolbar" aria-label="Formatting">
          {[...BLOCKS, null, ...MARKS].map((item) =>
            item ? (
              <button
                key={item[0]}
                type="button"
                disabled={preview}
                title={item[2]}
                aria-label={item[2]}
                data-mark={item[0]}
                // Keeps the owner's selection while the button is pressed.
                onMouseDown={(event) => event.preventDefault()}
                onClick={() => format(item[0])}
              >
                {item[1]}
              </button>
            ) : (
              <i key="line" aria-hidden="true" />
            ),
          )}
        </div>
        {tool && (
          <div className={styles.insert}>
            <input
              aria-label={tool === "image" ? "Image address" : "Link address"}
              placeholder="https://…"
              value={address}
              autoFocus
              onChange={(event) => setAddress(event.target.value)}
            />
            {tool === "image" && (
              <input
                aria-label="Alt text"
                placeholder="Alt text (required for images)"
                value={alt}
                onChange={(event) => setAlt(event.target.value)}
              />
            )}
            <button type="button" className="primary" onClick={insert}>
              Insert
            </button>
            <button type="button" onClick={() => setTool(null)}>
              Cancel
            </button>
          </div>
        )}
        <div className={styles.meta}>
          <span className="muted" aria-live="polite">
            {status.done ? `${status.done} ` : ""}
            {placeholders(body) > 0 && `${count(placeholders(body), "placeholder")} to replace · `}
            {count(words(body), "word")}
          </span>
          <button type="button" className="link" onClick={() => setPreview(!preview)}>
            {preview ? "Edit" : "Preview"}
          </button>
          <button type="button" className="link" onClick={() => setFull(!full)}>
            {full ? "Exit fullscreen" : "Fullscreen"}
          </button>
        </div>
        <div hidden={preview}>
          <Writing key={loaded} initial={body} area={area} onChange={write} />
        </div>
        {preview && (
          <div className={styles.shown}>
            <div className={styles.snippet}>
              <span className="muted">Search result preview</span>
              <strong>{seo.meta_title || "(no meta title)"}</strong>
              <span className="muted">/blog/{seo.slug || "…"}</span>
              <span>{seo.meta_description || "(no meta description)"}</span>
            </div>
            <div className={styles.snippet}>
              <span className="muted">Social card</span>
              <strong>{seo.og_title || "(no OG title)"}</strong>
              <span className="muted">{seo.og_description}</span>
            </div>
            <h2>{title || "(no title)"}</h2>
            <Preview body={body} />
          </div>
        )}
      </div>
      {status.error && (
        <p className="note error" role="alert">
          {status.error} Reload the page to see the latest version.
        </p>
      )}
      {all.map((panel) => (
        <details key={panel.id} className={styles.panel} open={panel.open}>
          <summary>{panel.label}</summary>
          <div>{panel.node}</div>
        </details>
      ))}
      <div className="row">
        {canExport ? (
          <>
            <button type="button" onClick={() => void copy()}>
              Copy
            </button>
            {id ? (
              (["md", "html", "docx"] as const).map((kind) => (
                <a
                  key={kind}
                  className="button"
                  href={`/blog-writer/export?brand=${brand}&draft=${id}&format=${kind}`}
                >
                  Download {kind === "docx" ? "Word" : `.${kind}`}
                </a>
              ))
            ) : (
              <button type="button" onClick={() => setSaid("Write something first.")}>
                Download .md
              </button>
            )}
          </>
        ) : (
          exportNote
        )}
        {pullNote ??
          (github && id ? (
            <PullRequest brand={brand} draft={id} />
          ) : (
            <button
              type="button"
              className={`${styles.generate} ${styles.dim}`}
              onClick={() =>
                setSaid(github ? "Write something first." : "Connect GitHub above first.")
              }
            >
              Open GitHub pull request
            </button>
          ))}
        <span className="muted" role="status">
          {said}
        </span>
      </div>
      <Info label="About pull requests" text>
        Pull requests need GitHub connected above. Writing and editing work without connecting. Kyro
        never publishes the article for you.
      </Info>
      {after}
    </div>
  );
}

export function CheckList({ checks }: { checks: { label: string; passed: boolean }[] }) {
  return (
    <ul className={styles.checks}>
      {checks.map((check) => (
        <li key={check.label} className={check.passed ? styles.yes : styles.no}>
          <span aria-hidden="true">{check.passed ? "✓" : "✗"}</span>
          <span className="hidden-text">{check.passed ? "Passed: " : "To do: "}</span>
          {check.label}
        </li>
      ))}
    </ul>
  );
}
