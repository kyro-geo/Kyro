"use client";

import { type ReactNode, useActionState, useId } from "react";

import {
  confirmApplied,
  decide,
  type ImproveState,
  makeChangeSet,
  markCopied,
  pullRequest,
  rewrite,
} from "./actions";

type Action = (state: ImproveState, form: FormData) => Promise<ImproveState>;

/** One button that posts hidden fields and shows the API's answer next to it. */
function Act({
  action,
  fields,
  label,
  busy,
  children,
}: {
  action: Action;
  fields: Record<string, string>;
  label: string;
  busy: string;
  children?: ReactNode;
}) {
  const [state, submit, pending] = useActionState<ImproveState, FormData>(action, {});
  return (
    <form action={submit} className="row">
      {Object.entries(fields).map(([name, value]) => (
        <input key={name} type="hidden" name={name} value={value} />
      ))}
      {children}
      <button className="button" disabled={pending}>
        {pending ? busy : label}
      </button>
      {state.error && (
        <p className="note error" role="alert">
          {state.error}
        </p>
      )}
      {state.done && (
        <p className="note" role="status">
          {state.done}
        </p>
      )}
    </form>
  );
}

/**
 * The key is the task and its latest job: a double click or a retry on the same page reuses it and
 * never reserves twice, while "Rewrite again" after a finished job is a new request.
 */
export function Rewrite({ brand, task, after }: { brand: string; task: string; after?: string }) {
  return (
    <Act
      action={rewrite}
      fields={{ brand, task, key: `${task}-${after ?? "first"}` }}
      label={after ? "Rewrite again · 2 credits" : "Rewrite this section · 2 credits"}
      busy="Starting…"
    />
  );
}

export function Decide({
  brand,
  edit,
  flagged,
}: {
  brand: string;
  edit: string;
  flagged: boolean;
}) {
  return (
    <div className="row">
      <Act
        action={decide}
        fields={{ brand, edit, decision: "accepted", confirm: flagged ? "yes" : "" }}
        label={flagged ? "Accept anyway" : "Accept"}
        busy="Saving…"
      />
      <Act
        action={decide}
        fields={{ brand, edit, decision: "rejected" }}
        label="Reject"
        busy="Saving…"
      />
    </div>
  );
}

export function MakeChangeSet({ brand, job }: { brand: string; job: string }) {
  return (
    <Act
      action={makeChangeSet}
      fields={{ brand, job }}
      label="Prepare the fixed page"
      busy="Preparing…"
    />
  );
}

export function Copied({ brand, change }: { brand: string; change: string }) {
  return <Act action={markCopied} fields={{ brand, change }} label="I copied it" busy="Saving…" />;
}

export function ConfirmApplied({ brand, change }: { brand: string; change: string }) {
  return (
    <Act
      action={confirmApplied}
      fields={{ brand, change }}
      label="Yes, it is live"
      busy="Saving…"
    />
  );
}

export function PullRequest({ brand, change }: { brand: string; change: string }) {
  const field = useId();
  return (
    <Act
      action={pullRequest}
      fields={{ brand, change }}
      label="Open GitHub pull request"
      busy="Opening…"
    >
      <label htmlFor={field}>File in your repository</label>
      <input id={field} name="path" required maxLength={300} placeholder="pages/services.html" />
    </Act>
  );
}
