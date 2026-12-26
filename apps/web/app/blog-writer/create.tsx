"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { type ReactNode, useActionState, useState } from "react";

import { startGitHub } from "@/app/settings/actions";
import { Heading, Info } from "@/components/info";
import type { ArticleDraft, BlogBrief, Fact, GitHubStatus } from "@/lib/api";
import { FORMATS, LANGUAGES } from "@/lib/blog";

import { type BlogState, generate } from "./actions";
import styles from "./blog.module.css";
import { Editor, type Panel } from "./editor";

type Choice = { id: string; topic: string; source: string };
const KINDS: { id: string; label: string; sources: string[] }[] = [
  { id: "topic", label: "Topic", sources: ["topic", "fix_first", "user"] },
  { id: "keyword", label: "Keyword", sources: ["keyword"] },
  { id: "prompt", label: "Prompt", sources: ["prompt"] },
];

/** "Create and Publish Article": one card for both ways to start (FR-5.1, FR-5.5). Generating needs
 * a topic from the table, because its brief decides the target questions; your own can be any. */
export function CreateArticle({
  brand,
  city,
  brief,
  topics,
  github,
  draft,
  facts,
  panels,
  after,
  canExport,
  exportNote,
  pullNote,
  costs,
}: {
  brand: string;
  city: string | null;
  brief: BlogBrief | null;
  topics: Choice[];
  github: GitHubStatus | null;
  /** The open draft, shown in the editor under the choices. */
  draft: ArticleDraft | null;
  facts: Fact[] | null;
  panels: Panel[];
  after?: ReactNode;
  canExport: boolean;
  exportNote?: ReactNode;
  pullNote?: ReactNode;
  costs: { article: number; metadata: number };
}) {
  const router = useRouter();
  const [mode, setMode] = useState<"ai" | "own">(draft?.mode === "own" ? "own" : "ai");
  const [kind, setKind] = useState("topic");
  const [topic, setTopic] = useState(brief?.topic ?? draft?.topic ?? "");
  // One key per topic opened: a double click reuses it and never reserves twice (BR-12).
  const newKey = () => `article-${crypto.randomUUID()}`;
  const [key, setKey] = useState(newKey);
  const [again, setAgain] = useState(false);
  // The draft this page made for "Write my own": its editor stays open as it is.
  const [mine, setMine] = useState<string | null>(null);
  const opened = `${brief?.task_id ?? ""}/${draft?.id ?? ""}`;
  const [seen, setSeen] = useState(opened);
  if (seen !== opened) {
    setSeen(opened);
    if (draft?.id !== mine || !draft) {
      setAgain(false);
      setKey(newKey());
      if (brief || draft) {
        setTopic(brief?.topic ?? draft?.topic ?? "");
        setMode(draft?.mode === "own" ? "own" : "ai");
      }
    }
  }
  const [state, submit, pending] = useActionState<BlogState, FormData>(generate, {});
  const ai = mode === "ai";
  const same = brief !== null && topic === brief.topic;
  const written = ai && draft?.mode === "generated" ? draft : null;
  const own = !ai && draft?.mode === "own" ? draft : null;
  const choose = (value: string) => {
    setTopic(value);
    const found = topics.find((t) => t.topic === value);
    if (found && found.id !== brief?.task_id)
      router.push(`/blog-writer?topic=${found.id}#create`, { scroll: false });
  };
  const sources = KINDS.find((k) => k.id === kind)?.sources ?? [];
  return (
    <section className="card" aria-labelledby="create" id="create-card">
      <Heading id="create" title="Create and Publish Article">
        Generate or write content, edit it, then publish it yourself or open a pull request
      </Heading>
      <p className="note info">
        {ai && (brief || written)
          ? `Selected: ${brief?.topic ?? written?.topic}`
          : "Selected from: nothing yet. Pick a topic above, or choose Write my own."}
      </p>
      {github?.connected ? (
        <p className="note info">
          GitHub connected. You can open a pull request after writing.{" "}
          {!github.repository && (
            <Link className="button" href="/settings?tab=connections">
              Choose a repository
            </Link>
          )}
        </p>
      ) : (
        github?.available && (
          <form action={startGitHub} className="note info">
            <input type="hidden" name="brand" value={brand} />
            <input type="hidden" name="from" value="blog" />
            Connect GitHub to open pull requests. You can still generate and edit without
            connecting. <button>Connect GitHub</button>
          </form>
        )
      )}
      <form action={submit} className={styles.form}>
        <input type="hidden" name="brand" value={brand} />
        <input type="hidden" name="task" value={same ? brief.task_id : (written?.task_id ?? "")} />
        <input type="hidden" name="key" value={key} />
        <fieldset className={`row ${styles.mode}`}>
          <legend className="hidden-text">Mode</legend>
          <strong aria-hidden="true">Mode:</strong>
          <label className={styles.check}>
            <input
              type="radio"
              name="mode"
              value="ai"
              checked={ai}
              onChange={() => {
                setMode("ai");
                setTopic(brief?.topic ?? "");
              }}
            />
            Generate with AI
          </label>
          <label className={styles.check}>
            <input
              type="radio"
              name="mode"
              value="own"
              checked={!ai}
              onChange={() => {
                setMode("own");
                setTopic("");
              }}
            />
            Write my own
          </label>
        </fieldset>
        {!ai && (
          <Info label="How your own text is checked" text>
            Write or paste your own text. Kyro won’t rewrite it. It flags unsupported numbers and
            placeholders for free.
          </Info>
        )}
        {ai && (
          <>
            <div className={styles.start}>
              <select
                aria-label="Start from"
                value={kind}
                onChange={(event) => setKind(event.target.value)}
              >
                {KINDS.map((k) => (
                  <option key={k.id} value={k.id}>
                    {k.label}
                  </option>
                ))}
              </select>
              <input
                name="topic"
                aria-label="Topic"
                list="blog-topics"
                required
                minLength={3}
                maxLength={200}
                value={topic}
                onChange={(event) => choose(event.target.value)}
                placeholder="Pick a topic from the table above"
              />
              <datalist id="blog-topics">
                {topics
                  .filter((t) => sources.includes(t.source))
                  .map((t) => (
                    <option key={t.id} value={t.topic} />
                  ))}
              </datalist>
              {written ? (
                <button type="button" onClick={() => setAgain(!again)}>
                  ↻ Refresh
                </button>
              ) : (
                <button className={`button ${styles.generate}`} disabled={pending || !same}>
                  {pending ? "Starting…" : "Generate Blog"}
                </button>
              )}
            </div>
            {written && again && (
              <p className="note">
                Refresh writes this article again for {costs.article} credits.{" "}
                <button className={styles.generate} disabled={pending || !written.task_id}>
                  {pending ? "Starting…" : `Regenerate (${costs.article} credits)`}
                </button>
              </p>
            )}
            {state.error && (
              <p className="note error" role="alert">
                {state.error}
              </p>
            )}
            {brief && same && !written && (
              <>
                <p className="note info">
                  {brief.existing_page ? (
                    <>
                      Your page <a href={brief.existing_page.url}>{brief.existing_page.title}</a>{" "}
                      already{" "}
                      {brief.existing_page.coverage === "partial" ? "partly covers" : "covers"} this
                      topic. Refreshing it may beat a new article.{" "}
                    </>
                  ) : (
                    "Existing-page check passed: no page on your site covers this topic. "
                  )}
                  <strong>Why this topic:</strong> {brief.why.join(" ")}
                </p>
                <fieldset className={styles.prompts}>
                  <legend className="muted">
                    Target prompts (used later to verify the result)
                  </legend>
                  {brief.prompts.map((prompt) => (
                    <label key={prompt.id} className={styles.check}>
                      <input
                        type="checkbox"
                        name="prompt"
                        value={prompt.id}
                        defaultChecked={prompt.selected}
                      />
                      {prompt.text}
                    </label>
                  ))}
                </fieldset>
              </>
            )}
            {brief && !written && (
              <div className={styles.options} key={brief.task_id}>
                <div>
                  <label htmlFor="brief-format">Format</label>
                  <select id="brief-format" name="format" defaultValue={brief.formats[0]}>
                    {brief.formats.map((f) => (
                      <option key={f} value={f}>
                        {FORMATS[f] ?? f}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label htmlFor="brief-language">Language</label>
                  <select id="brief-language" name="language" defaultValue="en">
                    {brief.languages.map((l) => (
                      <option key={l} value={l}>
                        {LANGUAGES[l] ?? l}
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label htmlFor="brief-city">City</label>
                  <input
                    id="brief-city"
                    name="city"
                    defaultValue={brief.city ?? city ?? ""}
                    maxLength={100}
                  />
                </div>
                <div>
                  <label htmlFor="brief-fee">Facts first: typical fee range</label>
                  <input
                    id="brief-fee"
                    name="facts"
                    maxLength={400}
                    placeholder="Empty gives a placeholder"
                  />
                </div>
                <div>
                  <label htmlFor="brief-deadline">Facts first: deadline or timeline</label>
                  <input
                    id="brief-deadline"
                    name="facts"
                    maxLength={400}
                    placeholder="Empty gives a placeholder"
                  />
                </div>
                <div className={styles.allow}>
                  <label className={styles.check}>
                    <input type="checkbox" name="external" /> Allow cited external facts
                  </label>
                  {brief.existing_page && (
                    <label className={styles.check}>
                      <input type="checkbox" name="refresh" value="yes" /> Refresh my existing page
                      instead ({brief.costs.article_refresh} credits)
                    </label>
                  )}
                </div>
              </div>
            )}
          </>
        )}
      </form>
      {(written || !ai) && (
        <Editor
          key={written?.id ?? (own && own.id !== mine ? own.id : "own")}
          brand={brand}
          draft={written ?? own}
          own={!ai}
          facts={facts}
          panels={panels}
          canExport={canExport}
          exportNote={exportNote}
          github={Boolean(github?.connected && github.repository)}
          pullNote={pullNote}
          metadataCost={costs.metadata}
          onCreated={setMine}
          after={written || own ? after : undefined}
        />
      )}
    </section>
  );
}
