"use client";

import { useActionState, useState } from "react";

import { Info } from "@/components/info";
import { type ActionState, pinQuestion, spotCheck, testNewQuery } from "./actions";
import styles from "./queries.module.css";

export function PinButton({
  brand,
  prompt,
  pinned,
  question,
}: {
  brand: string;
  prompt: string;
  pinned: boolean;
  question: string;
}) {
  const [state, submit, pending] = useActionState<ActionState, FormData>(pinQuestion, {});
  return (
    <form action={submit}>
      <input type="hidden" name="brand" value={brand} />
      <input type="hidden" name="prompt" value={prompt} />
      <input type="hidden" name="pinned" value={String(!pinned)} />
      <button
        className="link"
        disabled={pending}
        aria-pressed={pinned}
        aria-label={`${pinned ? "Unpin" : "Pin"}: ${question}`}
      >
        {pinned ? "Pinned" : "Pin"}
      </button>
      {state.error && (
        <p className="note error" role="alert">
          {state.error}
        </p>
      )}
    </form>
  );
}

/** Asks the pinned questions again on every engine of the plan (FR-2.16). */
export function SpotCheckButton({
  brand,
  prompts,
  left,
  idempotencyKey,
}: {
  brand: string;
  prompts: string[];
  left: number | null;
  idempotencyKey: string;
}) {
  const [state, submit, pending] = useActionState<ActionState, FormData>(spotCheck, {});
  const none = prompts.length === 0;
  return (
    <form action={submit} className="push row">
      <input type="hidden" name="brand" value={brand} />
      <input type="hidden" name="key" value={idempotencyKey} />
      {prompts.map((id) => (
        <input key={id} type="hidden" name="prompt" value={id} />
      ))}
      <button
        className="button"
        disabled={pending || none || left === 0}
        title={none ? "Pin up to 5 questions to check them now." : undefined}
      >
        Spot-check pinned{left !== null && ` (${left} left)`}
      </button>
      {none && <span className="hidden-text">Pin up to 5 questions to check them now.</span>}
      {state.error && (
        <p className="note error" role="alert">
          {state.error}
        </p>
      )}
      {state.done && (
        <p className="note info" role="status">
          {state.done}
        </p>
      )}
    </form>
  );
}

/** "+ Test new query" opens a card with one question (FR-2.12). */
export function NewQuery({
  brand,
  engines,
  left,
  idempotencyKey,
}: {
  brand: string;
  engines: number;
  left: number | null;
  idempotencyKey: string;
}) {
  const [open, setOpen] = useState(false);
  const [state, submit, pending] = useActionState<ActionState, FormData>(testNewQuery, {});
  if (!open)
    return (
      <button type="button" className="primary" onClick={() => setOpen(true)}>
        + Test new query
      </button>
    );
  return (
    <form action={submit} className={`card ${styles.new_query}`} aria-labelledby="new-query">
      <h2 id="new-query">Test a new query</h2>
      <input type="hidden" name="brand" value={brand} />
      <input type="hidden" name="key" value={idempotencyKey} />
      <label htmlFor="new-query-text" className="hidden-text">
        Your question
      </label>
      <input
        id="new-query-text"
        name="text"
        required
        minLength={5}
        maxLength={300}
        placeholder="Type a question your customers might ask…"
      />
      <div className="row">
        <button className="primary" disabled={pending || left === 0}>
          {pending ? "Asking…" : `Run on ${engines} ${engines === 1 ? "engine" : "engines"}`}
        </button>
        <button type="button" onClick={() => setOpen(false)}>
          Cancel
        </button>
        {left !== null && <span className="muted">Uses 1 spot-check · {left} left this month</span>}
      </div>
      <Info label="What happens next" text>
        Kyro sorts it by funnel stage, asks it now, and tracks it weekly if your plan has room.
        Questions that name your business are left out of comparisons. The score includes a new
        question only from the next full week.
      </Info>
      {state.error && (
        <p className="note error" role="alert">
          {state.error}
        </p>
      )}
      {state.done && (
        <p className="note info" role="status">
          {state.done}
        </p>
      )}
    </form>
  );
}
