"use client";

import { useActionState } from "react";

import { type ActionState, setGapStatus } from "./actions";

/** BR-34: Open, In progress (submitted), Done (listed). Only a later probe sets Verified. */
export function GapStatus(props: { brand: string; source: string; status: string }) {
  const [state, submit, pending] = useActionState<ActionState, FormData>(setGapStatus, {});
  const moves: [string, string][] =
    props.status === "open"
      ? [
          ["in_progress", "Mark as submitted"],
          ["done", "Mark as listed"],
        ]
      : props.status === "in_progress"
        ? [
            ["done", "Mark as listed"],
            ["open", "Undo"],
          ]
        : props.status === "done"
          ? [["in_progress", "Not listed yet"]]
          : [];
  return (
    <form action={submit} className="row">
      <input type="hidden" name="brand" value={props.brand} />
      <input type="hidden" name="source" value={props.source} />
      {moves.map(([status, label]) => (
        <button
          key={status}
          className="button"
          name="status"
          value={status}
          disabled={pending}
          aria-label={`${label}: ${props.source}`}
        >
          {label}
        </button>
      ))}
      {state.error && (
        <p className="note error" role="alert">
          {state.error}
        </p>
      )}
    </form>
  );
}

export function CollapseAll() {
  const all = (open: boolean) =>
    document.querySelectorAll<HTMLDetailsElement>("details[data-section]").forEach((d) => {
      d.open = open;
    });
  return (
    <div className="row">
      <button type="button" className="button" onClick={() => all(false)}>
        Collapse All
      </button>
      <button type="button" className="button" onClick={() => all(true)}>
        Expand All
      </button>
    </div>
  );
}
