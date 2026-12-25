"use client";

import Link from "next/link";
import { useEffect, useRef, useState, useTransition } from "react";

import type { OffsiteAllowance, OffsiteDraft, Reviews } from "@/lib/api";

import { createDraft, editDraft } from "./actions";
import { Checks, copy, Remaining } from "./workspace";

type Platform = Reviews["rows"][number];
const LANGUAGES: [string, string][] = [
  ["en", "English"],
  ["ur-Latn", "Roman Urdu"],
  ["ur", "Urdu"],
];

/** FR-7.2: a review request the owner sends. There is no send action (BR-38). */
export function ReviewWorkspace({
  brand,
  platform,
  allowance,
}: {
  brand: string;
  platform: Platform;
  allowance: OffsiteAllowance | null;
}) {
  const [language, setLanguage] = useState("en");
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
      const reply = await createDraft(brand, "review", platform.platform, language);
      if (reply.draft) {
        setDraft(reply.draft);
        setText(reply.draft.body);
      } else setSaid({ error: reply.error, upgrade: reply.upgrade });
    });
  const left =
    allowance && allowance.drafts_limit !== null
      ? Math.max(allowance.drafts_limit - allowance.drafts_used, 0)
      : null;
  const fresh = draft !== null && text === draft.body;

  return (
    <section className="card" aria-label={`Review request: ${platform.name}`}>
      <div className="row">
        <h3>Review request: {platform.name}</h3>
        <a className="button push" href="/offsite#reviews">
          Close
        </a>
      </div>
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
        <button className="button primary" onClick={begin} disabled={pending}>
          {pending && !draft ? "Drafting…" : draft ? "Draft again" : "Draft request"}
        </button>
        <span className="muted">
          {left === null
            ? "No credits used."
            : `Uses 1 of your ${left} drafts left this month, unless you drafted the same one already · no credits used`}
        </span>
      </div>
      {said.error && (
        <p className="note error" role="alert">
          {said.error} {said.upgrade && <Link href="/settings?tab=billing">See plans</Link>}
        </p>
      )}
      {draft && (
        <>
          <label htmlFor={`request-${platform.platform}`}>
            Message (paste your review link where it says [ADD REVIEW LINK])
          </label>
          <textarea
            id={`request-${platform.platform}`}
            ref={area}
            rows={9}
            value={text}
            maxLength={4000}
            dir={draft.language === "ur" ? "rtl" : "ltr"}
            lang={draft.language === "en" ? "en" : "ur"}
            onChange={(e) => setText(e.target.value)}
          />
          <div aria-live="polite">
            {pending && !fresh ? <p className="muted">Checking…</p> : <Checks draft={draft} />}
          </div>
          <div className="row">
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
          <p className="note info">
            Kyro never sends this. Send it yourself, only to customers who really used your service,
            and never offer a discount or gift for a review.
          </p>
        </>
      )}
    </section>
  );
}
