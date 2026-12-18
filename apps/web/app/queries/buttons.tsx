"use client";

import { useActionState } from "react";

import { type ActionState, pinQuestion, spotCheck } from "./actions";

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
        className="button"
        disabled={pending}
        aria-pressed={pinned}
        aria-label={`${pinned ? "Unpin" : "Pin"}: ${question}`}
      >
        {pinned ? "📌 Pinned" : "Pin"}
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
    <form action={submit} className="row">
      <input type="hidden" name="brand" value={brand} />
      <input type="hidden" name="key" value={idempotencyKey} />
      {prompts.map((id) => (
        <input key={id} type="hidden" name="prompt" value={id} />
      ))}
      <button className="button" disabled={pending || none || left === 0}>
        Spot-check pinned{left !== null && ` (${left} left)`}
      </button>
      {none && <span className="muted">Pin up to 5 questions to check them now.</span>}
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
