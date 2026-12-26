"use client";

import Link from "next/link";
import { useEffect, useRef, useState, useTransition } from "react";

import { Info } from "@/components/info";
import type { OffsiteAllowance, OffsiteDraft, RedditPanel } from "@/lib/api";

import { createDraft, editDraft } from "./actions";
import { ThreadStatus } from "./forms";
import { Checks, copy, Remaining } from "./workspace";

type Thread = RedditPanel["threads"][number];
const LANGUAGES: [string, string][] = [
  ["en", "English"],
  ["ur-Latn", "Roman Urdu"],
  ["ur", "Urdu"],
];

/** FR-7.8, UC-28: the reply workspace. Kyro drafts; the owner reads the thread and posts. */
export function ReplyWorkspace({
  brand,
  thread,
  allowance,
}: {
  brand: string;
  thread: Thread;
  allowance: OffsiteAllowance | null;
}) {
  const [language, setLanguage] = useState("en");
  const [paste, setPaste] = useState("");
  const [draft, setDraft] = useState<OffsiteDraft | null>(null);
  const [text, setText] = useState("");
  const [said, setSaid] = useState<{ error?: string; upgrade?: boolean; copied?: string }>({});
  const [pending, start] = useTransition();
  const area = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    if (!draft || text === draft.body) return;
    const timer = setTimeout(() => {
      start(async () => {
        const reply = await editDraft(brand, draft.id, text);
        if (reply.draft) setDraft(reply.draft);
        else setSaid({ error: reply.error });
      });
    }, 600);
    return () => clearTimeout(timer);
  }, [brand, draft, text]);

  const begin = () =>
    start(async () => {
      setSaid({});
      const reply = await createDraft(brand, "thread", thread.key, language, paste);
      if (reply.draft) {
        setDraft(reply.draft);
        setText(reply.draft.body);
      } else setSaid({ error: reply.error, upgrade: reply.upgrade });
    });
  // The button that opened this workspace asked for the draft. Asking again for the same one this
  // month returns it, uncounted, so a reload costs nothing.
  const asked = useRef(false);
  useEffect(() => {
    if (asked.current) return;
    asked.current = true;
    begin();
  });
  const left =
    allowance && allowance.drafts_limit !== null
      ? Math.max(allowance.drafts_limit - allowance.drafts_used, 0)
      : null;
  const fresh = draft !== null && text === draft.body;
  const urdu = draft?.language === "ur";

  return (
    <section className="card" aria-label={`Reply workspace: ${thread.title}`}>
      <div className="row">
        <h3>Reply workspace: {thread.title}</h3>
        <a className="button push" href="/offsite#reddit">
          Close
        </a>
      </div>
      <p className="muted">
        <b>Why this thread:</b> AI {thread.evidence}
        {thread.questions[0] ? `, for “${thread.questions[0]}”` : ""}.
      </p>
      <div className="row">
        <label>
          Language
          <select value={language} onChange={(e) => setLanguage(e.target.value)}>
            {LANGUAGES.map(([id, name]) => (
              <option key={id} value={id}>
                {name}
              </option>
            ))}
          </select>
        </label>
      </div>
      <label htmlFor={`paste-${thread.key}`}>
        The comment you want to answer (optional, pasted from the thread)
      </label>
      <textarea
        id={`paste-${thread.key}`}
        rows={3}
        maxLength={2000}
        value={paste}
        onChange={(e) => setPaste(e.target.value)}
      />
      <div className="row">
        <button className="button primary" onClick={begin} disabled={pending}>
          {pending && !draft ? "Drafting…" : draft ? "Draft again" : "Draft reply"}
        </button>
        <span className="muted">
          {left === null
            ? "No credits used."
            : `Uses 1 of your ${left} drafts left this month (up to 5 Reddit drafts a day), unless you drafted the same one already · no credits used`}
        </span>
      </div>
      {said.error && (
        <p className="note error" role="alert">
          {said.error} {said.upgrade && <Link href="/settings?tab=billing">See plans</Link>}
        </p>
      )}
      {draft && (
        <>
          {draft.note && <p className="note info">{draft.note}</p>}
          <label htmlFor={`reply-${thread.key}`}>Reply (built only from facts on your site)</label>
          <textarea
            id={`reply-${thread.key}`}
            ref={area}
            rows={8}
            value={text}
            maxLength={4000}
            dir={urdu ? "rtl" : "ltr"}
            lang={draft.language === "en" ? "en" : "ur"}
            onChange={(e) => setText(e.target.value)}
          />
          <div aria-live="polite">
            {pending && !fresh ? <p className="muted">Checking…</p> : <Checks draft={draft} />}
          </div>
          <div className="row">
            <a className="button" href={thread.url} target="_blank" rel="noopener noreferrer">
              Open thread
            </a>
            <button
              className="button"
              disabled={!fresh || !draft.ready}
              onClick={async () => setSaid({ copied: await copy(area.current) })}
            >
              Copy
            </button>
            {fresh && !draft.ready && (
              <button
                className="button"
                onClick={async () => setSaid({ copied: await copy(area.current) })}
              >
                Copy anyway
              </button>
            )}
            <Remaining draft={draft} />
            {said.copied && <span role="status">{said.copied}</span>}
          </div>
          <div className="titled muted">
            <span>Kyro never posts for you.</span>
            <Info label="what to do next">
              Read the thread and the community rules, post it yourself, then mark it as posted. Do
              not post the same text in several communities.
            </Info>
          </div>
        </>
      )}
      <ThreadStatus brand={brand} thread={thread.key} status={thread.status} />
    </section>
  );
}
