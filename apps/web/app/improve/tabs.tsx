"use client";

import Link from "next/link";
import { useActionState, useState } from "react";

import { Info } from "@/components/info";
import type { Fact, OptEdit } from "@/lib/api";
import { dateTime } from "@/lib/words";

import {
  buildJsonLd,
  deleteFact,
  type ImproveState,
  type JsonLdState,
  markCopied,
  saveFact,
} from "./actions";
import styles from "./improve.module.css";

async function toClipboard(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    return false;
  }
}

/** Copies the fixed text, then Kyro records it. The owner pastes it: Kyro never publishes. */
export function CopyHtml({ brand, change, html }: { brand: string; change: string; html: string }) {
  const [state, submit, pending] = useActionState<ImproveState, FormData>(
    async (before, form) =>
      (await toClipboard(html))
        ? markCopied(before, form)
        : { error: "Your browser blocked the clipboard. Download the HTML instead." },
    {},
  );
  return (
    <form action={submit} className="row">
      <input type="hidden" name="brand" value={brand} />
      <input type="hidden" name="change" value={change} />
      <button className="primary" disabled={pending}>
        {pending ? "Copying…" : "Copy HTML"}
      </button>
      <Message error={state.error} done={state.done && `Copied. ${state.done}`} />
    </form>
  );
}

function Message({ error, done }: { error?: string; done?: string }) {
  if (error)
    return (
      <p className="note error" role="alert">
        {error}
      </p>
    );
  return done ? (
    <p className="note" role="status">
      {done}
    </p>
  ) : null;
}

const TYPES = [
  ["FAQPage", "FAQ"],
  ["Organization", "Business"],
  ["Article", "Article"],
  ["Product", "Product or service"],
] as const;

/** FR-4.5. `faqs` are the ones the owner accepted: the block may only hold what the page shows. */
export function JsonLdPanel({
  brand,
  page,
  faqs,
}: {
  brand: string;
  page: string;
  faqs: OptEdit[];
}) {
  const [state, submit, pending] = useActionState<JsonLdState, FormData>(buildJsonLd, {});
  const [type, setType] = useState<string>(faqs.length ? "FAQPage" : "Organization");
  const [copied, setCopied] = useState("");
  const { block } = state;
  return (
    <section aria-label="JSON-LD">
      <Info label="What JSON-LD is" text>
        Machine-readable facts about this page. Built from your stored page, profile and accepted
        FAQs. No credits used.
      </Info>
      <form action={submit} className="row" onSubmit={() => setCopied("")}>
        <input type="hidden" name="brand" value={brand} />
        <input type="hidden" name="page" value={page} />
        {faqs.map((faq) => (
          <span key={faq.id}>
            <input type="hidden" name="question" value={faq.question ?? ""} />
            <input type="hidden" name="answer" value={faq.final_text ?? faq.proposed} />
          </span>
        ))}
        <label htmlFor="jsonld-type">Type</label>
        <select
          id="jsonld-type"
          name="type"
          value={type}
          onChange={(event) => setType(event.target.value)}
        >
          {TYPES.map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
        <button disabled={pending || (type === "FAQPage" && faqs.length === 0)}>
          {pending ? "Building…" : "Build JSON-LD"}
        </button>
      </form>
      {type === "FAQPage" && faqs.length === 0 && (
        <p className="muted">
          Accept an FAQ first. The block may only hold FAQs shown on the page.
        </p>
      )}
      <Message error={state.error} />
      {block && (
        <>
          <p className="row">
            <span className={`tag ${block.valid ? "success" : "error"}`}>
              {block.valid ? "Valid" : "Not valid"}
            </span>
            {!block.complete && <span className="tag warning">Fill the marked places first</span>}
            {block.data_as_of && (
              <span className="muted">Page as of {dateTime(block.data_as_of)}</span>
            )}
          </p>
          <pre className={styles.code} tabIndex={0} aria-label="JSON-LD code">
            {block.script}
          </pre>
          {[...block.problems, ...block.notes].map((line) => (
            <p key={line} className="muted">
              {line}
            </p>
          ))}
          <div className="row">
            <button
              type="button"
              onClick={async () =>
                setCopied(
                  (await toClipboard(block.script))
                    ? "Copied. Paste it before the closing body tag."
                    : "Your browser blocked the clipboard. Select the code and copy it.",
                )
              }
            >
              Copy JSON-LD
            </button>
            <span role="status" className="muted">
              {copied}
            </span>
          </div>
        </>
      )}
    </section>
  );
}

const SHOWN = 20;

/** FR-4.12: every fact with its source. `editable` is the plan's right; the server checks it. */
export function EvidencePanel({
  brand,
  facts,
  editable,
}: {
  brand: string;
  facts: Fact[];
  editable: boolean;
}) {
  const [all, setAll] = useState(false);
  const [editing, setEditing] = useState<string | null>(null);
  return (
    <section aria-label="Evidence">
      <p className="muted">
        The facts a rewrite may use. A number or claim that is not here is never written.
      </p>
      {editable ? (
        <FactForm brand={brand} />
      ) : (
        <p className="muted">
          Adding and changing facts starts on Starter. <Link href="/pricing">See plans</Link>
        </p>
      )}
      {facts.length === 0 && <p className="muted">No facts yet. They appear after a scan.</p>}
      <ul className={styles.facts_list}>
        {(all ? facts : facts.slice(0, SHOWN)).map((fact) => (
          <li key={fact.id}>
            {editing === fact.id ? (
              <FactForm brand={brand} fact={fact} close={() => setEditing(null)} />
            ) : (
              <>
                <span>
                  {fact.text}
                  <span className="muted">{source(fact)}</span>
                </span>
                {editable && (
                  <span className="row">
                    {fact.source !== "crawled" && (
                      <button
                        type="button"
                        className="link"
                        aria-label={`Edit: ${fact.text}`}
                        onClick={() => setEditing(fact.id)}
                      >
                        Edit
                      </button>
                    )}
                    <DeleteFact brand={brand} fact={fact} />
                  </span>
                )}
              </>
            )}
          </li>
        ))}
      </ul>
      {facts.length > SHOWN && (
        <button type="button" className="link" onClick={() => setAll(!all)}>
          {all ? "Show fewer" : `Show all ${facts.length} facts`}
        </button>
      )}
    </section>
  );
}

function source(fact: Fact): string {
  if (fact.source === "user") return "Provided by you";
  if (fact.source === "external") return `Outside source: ${fact.url}`;
  return fact.url ? `Crawled page ${new URL(fact.url).pathname}` : "Crawled page";
}

function DeleteFact({ brand, fact }: { brand: string; fact: Fact }) {
  const [state, submit, pending] = useActionState<ImproveState, FormData>(deleteFact, {});
  return (
    <form action={submit}>
      <input type="hidden" name="brand" value={brand} />
      <input type="hidden" name="fact" value={fact.id} />
      <button className="link" disabled={pending} aria-label={`Delete: ${fact.text}`}>
        {pending ? "Deleting…" : "Delete"}
      </button>
      <Message error={state.error} />
    </form>
  );
}

function FactForm({ brand, fact, close }: { brand: string; fact?: Fact; close?: () => void }) {
  const [state, submit, pending] = useActionState<ImproveState, FormData>(async (before, form) => {
    const after = await saveFact(before, form);
    if (!after.error) close?.();
    return after;
  }, {});
  const field = fact?.id ?? "new";
  return (
    <form action={submit} className={styles.fact_form}>
      <input type="hidden" name="brand" value={brand} />
      <input type="hidden" name="fact" value={fact?.id ?? ""} />
      <label htmlFor={`fact-${field}`}>{fact ? "Fact" : "Add a fact"}</label>
      <input
        id={`fact-${field}`}
        name="text"
        required
        minLength={3}
        maxLength={500}
        defaultValue={fact?.text}
        placeholder="e.g. A check-up takes 30 minutes"
      />
      <label htmlFor={`source-${field}`}>Web address, if it comes from another site</label>
      <input
        id={`source-${field}`}
        name="url"
        type="url"
        defaultValue={fact?.url ?? ""}
        placeholder="https://"
      />
      <div className="row">
        <button disabled={pending}>{pending ? "Saving…" : fact ? "Save fact" : "Add fact"}</button>
        {close && (
          <button type="button" className="link" onClick={close}>
            Cancel
          </button>
        )}
      </div>
      <Message {...state} />
    </form>
  );
}
