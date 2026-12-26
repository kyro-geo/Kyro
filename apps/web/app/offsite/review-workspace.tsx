"use client";

import Link from "next/link";
import { useEffect, useRef, useState, useTransition } from "react";

import { Info } from "@/components/info";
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

  const begin = (wanted = language) =>
    start(async () => {
      setSaid({});
      const reply = await createDraft(brand, "review", platform.platform, wanted);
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

  return (
    <section className="card" aria-label={`Review request: ${platform.name}`}>
      <div className="row">
        <h3>Review request: {platform.name}</h3>
        <a className="button push" href="/offsite#reviews">
          Close
        </a>
      </div>
      <div className="row">
        <div className="segmented" role="group" aria-label="Language">
          {LANGUAGES.map(([id, name]) => (
            <button
              key={id}
              type="button"
              aria-pressed={language === id}
              disabled={pending}
              onClick={() => {
                setLanguage(id);
                begin(id);
              }}
            >
              {name}
            </button>
          ))}
        </div>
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
          <div className="titled muted">
            <span>Kyro never sends this. Never offer a gift or discount for a review.</span>
            <Info label="what to do next">
              Send it yourself, only to customers who really used your service.
            </Info>
          </div>
        </>
      )}
    </section>
  );
}
