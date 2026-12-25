"use client";

import { useActionState } from "react";

import { type ActionState, askTeam, writeBack } from "./actions";

function Said({ state }: { state: ActionState }) {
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

export function AskForm({ brand }: { brand?: string }) {
  const [state, submit, pending] = useActionState<ActionState, FormData>(askTeam, {});
  return (
    <form action={submit} className="stack">
      {brand && <input type="hidden" name="brand" value={brand} />}
      <label htmlFor="help-question">Your question</label>
      <textarea
        id="help-question"
        name="question"
        rows={4}
        required
        minLength={3}
        maxLength={2000}
        aria-describedby="help-hint"
      />
      <p id="help-hint" className="muted">
        Do not send passwords or card numbers. The team never asks for them.
      </p>
      <div className="row">
        <button className="primary" disabled={pending}>
          {pending ? "Sending…" : "Send to the team"}
        </button>
      </div>
      <Said state={state} />
    </form>
  );
}

export function WriteBackForm({ ticket }: { ticket: string }) {
  const [state, submit, pending] = useActionState<ActionState, FormData>(writeBack, {});
  return (
    <form action={submit} className="stack">
      <input type="hidden" name="ticket" value={ticket} />
      <label htmlFor={`more-${ticket}`}>Add to this question</label>
      <textarea
        id={`more-${ticket}`}
        name="body"
        rows={2}
        required
        minLength={3}
        maxLength={2000}
      />
      <div className="row">
        <button disabled={pending}>{pending ? "Sending…" : "Send"}</button>
      </div>
      <Said state={state} />
    </form>
  );
}
