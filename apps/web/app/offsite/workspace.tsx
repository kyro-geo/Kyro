"use client";

import Link from "next/link";
import { useEffect, useRef, useState, useTransition } from "react";

import { Info } from "@/components/info";
import type { CitationGaps, OffsiteAllowance, OffsiteDraft } from "@/lib/api";

import { createDraft, editDraft } from "./actions";
import { GapStatus } from "./forms";

type Gap = CitationGaps["rows"][number];
const LISTING = new Set(["directory", "review"]);

/** Copy to the clipboard, or select the text when the browser refuses. */
export async function copy(area: HTMLTextAreaElement | null): Promise<string> {
  if (!area) return "";
  try {
    await navigator.clipboard.writeText(area.value);
    return "Copied.";
  } catch {
    area.select();
    return "Select the text and copy it.";
  }
}

export function Checks({ draft }: { draft: OffsiteDraft }) {
  return (
    <ul className="muted" aria-label="Live checks">
      {draft.checks.map((c) => (
        <li key={c.id}>
          <span aria-hidden="true">{c.passed ? "✓ " : "✗ "}</span>
          <span className="hidden-text">{c.passed ? "Passed: " : "Failed: "}</span>
          {c.label}
          {c.detail && ` (${c.detail})`}
        </li>
      ))}
    </ul>
  );
}

export function Remaining({ draft }: { draft: OffsiteDraft }) {
  const { drafts_limit: limit, drafts_used: used } = draft.allowance;
  if (limit === null) return <span className="muted">No credits used.</span>;
  return (
    <span className="muted">
      {Math.max(limit - used, 0)} of {limit} drafts left this month · no credits used
    </span>
  );
}

/** FR-7.1, UC-29: the Listing workspace. Kyro never submits for the owner (BR-38). */
export function ListingWorkspace({
  brand,
  gap,
  allowance,
}: {
  brand: string;
  gap: Gap;
  allowance: OffsiteAllowance | null;
}) {
  const [draft, setDraft] = useState<OffsiteDraft | null>(null);
  const [text, setText] = useState("");
  const [said, setSaid] = useState<{ error?: string; upgrade?: boolean; copied?: string }>({});
  const [pending, start] = useTransition();
  const area = useRef<HTMLTextAreaElement>(null);
  const listing = gap.kind ? LISTING.has(gap.kind) : true;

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
      const reply = await createDraft(brand, "gap", gap.source);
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
    <section className="card" aria-label={`Listing workspace: ${gap.source}`}>
      <div className="row">
        <h3>
          {listing ? "Listing workspace" : "Outreach note"}: {gap.example_title ?? gap.source}
        </h3>
        <a className="button push" href="/offsite#gaps">
          Close
        </a>
      </div>
      <p className="muted">
        <b>Why this source:</b> AI cites it in {gap.prompts_affected} of your tracked questions for{" "}
        {gap.cited_for.join(", ") || "other businesses"} and not for you.
        {!listing && " This source is not a listing, so the draft is a short outreach note."}
      </p>
      {gap.questions.length > 0 && (
        <ul className="muted" aria-label="Questions where it is cited">
          {gap.questions.map((q) => (
            <li key={q}>{q}</li>
          ))}
        </ul>
      )}
      {said.error && (
        <p className="note error" role="alert">
          {said.error} {said.upgrade && <Link href="/settings?tab=billing">See plans</Link>}
        </p>
      )}
      {draft ? (
        <>
          <label htmlFor={`draft-${gap.source}`}>Draft (built only from facts on your site)</label>
          <textarea
            id={`draft-${gap.source}`}
            ref={area}
            rows={9}
            value={text}
            maxLength={4000}
            onChange={(e) => setText(e.target.value)}
          />
          <div aria-live="polite">
            {pending && !fresh ? <p className="muted">Checking…</p> : <Checks draft={draft} />}
          </div>
          <ol className="muted">
            <li>Open the source and find its “add your business” or “claim listing” page.</li>
            <li>Paste the text and fill the placeholders.</li>
            <li>Submit it yourself, then mark it below.</li>
          </ol>
          <div className="row">
            <a className="button" href={gap.example_url} target="_blank" rel="noopener noreferrer">
              Open source page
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
          <GapStatus brand={brand} source={gap.source} status={gap.status} />
          <div className="titled muted">
            <span>Kyro never submits for you.</span>
            <Info label="what to do next">
              After you list, later probes show whether AI now cites this source for your business;
              then the status becomes Verified.
            </Info>
          </div>
        </>
      ) : (
        !said.error && (
          <div className="row">
            <button className="button primary" onClick={begin} disabled={pending}>
              {pending ? "Drafting…" : listing ? "Draft listing text" : "Draft outreach note"}
            </button>
            <span className="muted">
              {left === null
                ? "No credits used."
                : `Uses 1 of your ${left} drafts left this month, unless you drafted it already · no credits used`}
            </span>
          </div>
        )
      )}
    </section>
  );
}
