"use client";

import { useActionState } from "react";

import {
  refreshOffsite,
  type ActionState,
  setGapStatus,
  setReviewStatus,
  setThreadStatus,
} from "./actions";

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

/** Re-reads the stored answers; it costs nothing and runs no probe (BR-44). */
export function Refresh() {
  return (
    <form action={refreshOffsite}>
      <button className="button" aria-label="Refresh: re-read stored data, no cost">
        Refresh
      </button>
    </form>
  );
}

/** FR-7.8: the owner marks a thread as posted, with their comment link. Kyro never posts. */
export function ThreadStatus(props: { brand: string; thread: string; status: string }) {
  const [state, submit, pending] = useActionState<ActionState, FormData>(setThreadStatus, {});
  if (props.status === "verified") return null;
  return (
    <form action={submit} className="row">
      <input type="hidden" name="brand" value={props.brand} />
      <input type="hidden" name="thread" value={props.thread} />
      {props.status === "open" && (
        <label>
          Link to your comment (optional)
          <input type="url" name="comment_url" placeholder="Your comment's link on the thread" />
        </label>
      )}
      {props.status === "open" ? (
        <button className="button primary" name="status" value="done" disabled={pending}>
          Mark as posted
        </button>
      ) : (
        <>
          {props.status === "in_progress" && (
            <button className="button" name="status" value="done" disabled={pending}>
              Mark as done
            </button>
          )}
          {props.status === "done" && (
            <span role="status">Marked as posted. The weekly comparison is scheduled.</span>
          )}
          <button className="button" name="status" value="open" disabled={pending}>
            Undo
          </button>
        </>
      )}
      {state.error && (
        <p className="note error" role="alert">
          {state.error}
        </p>
      )}
    </form>
  );
}

/** FR-7.2: Not started, Requested, Done, set by the owner. Only a later probe sets Verified. */
export function ReviewStatus(props: { brand: string; platform: string; status: string }) {
  const [state, submit, pending] = useActionState<ActionState, FormData>(setReviewStatus, {});
  if (props.status === "verified") return null;
  const moves: [string, string][] = [
    ["open", "Not started"],
    ["in_progress", "Requested"],
    ["done", "Done"],
  ];
  return (
    <form action={submit}>
      <input type="hidden" name="brand" value={props.brand} />
      <input type="hidden" name="platform" value={props.platform} />
      <select
        name="status"
        aria-label={`Your status: ${props.platform}`}
        defaultValue={props.status}
        disabled={pending}
        onChange={(event) => event.currentTarget.form?.requestSubmit()}
      >
        {moves.map(([status, label]) => (
          <option key={status} value={status}>
            {label}
          </option>
        ))}
      </select>
      {state.error && (
        <p className="note error" role="alert">
          {state.error}
        </p>
      )}
    </form>
  );
}
